"""Parallel arm recovery, recording equivalence and status privacy. SOFTWARE TEST."""
import gzip
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from xml.etree import ElementTree as ET
from city.micro.learn.sequences.common import REPO
from city.micro.learn.sequences import common, run
from city.micro.learn.sequences.test_sequence_restart import tiny


def test_two_arms_and_worker_sigkill(tmp_path, monkeypatch):
    net = tiny(tmp_path)
    root = tmp_path / 'outside_result'
    common.freeze(root, {'net_F': net, 'net_D': net}, 'proof')
    pair = root / 'seed_101'
    pair.mkdir()
    payload = b'<routes><trip id="a" depart="0" from="in" to="out"/></routes>'
    for side in ('F', 'D'):
        (pair / f'{side}.trips.xml.gz').write_bytes(gzip.compress(payload, mtime=0))
    script = '''from pathlib import Path
import sys, os, signal
from city.micro.learn.sequences import run
root=Path(sys.argv[1])
os.environ['NUMBA_CACHE_DIR']=str(root/'cache')
# This tiny graph needs no city-sized initialization reserve.
original_wait=run.wait_resources
run.wait_resources=lambda root, folder, reserve_mb=0: original_wait(root, folder)
def stop(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM,stop)
# The tiny pair is prepared above; exercise the real CLI and arm workers.
run.prepare=lambda *args: None
run.check_pair=lambda *args: None
sys.argv=['run.py',str(root),'--jobs','2','--proof']
run.main()
'''
    proc = subprocess.Popen([sys.executable, '-c', script, str(root)], cwd=REPO)
    try:
        until = time.monotonic() + 40
        workers = root / 'workers.json'
        while not workers.exists() and time.monotonic() < until:
            time.sleep(.02)
        pids = common.read(workers)
        os.kill(int(next(iter(pids))), signal.SIGKILL)
        assert proc.wait(timeout=50) == 0
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
    assert all((pair / side / 'complete.json').exists() for side in ('F','D'))
    assert (pair / 'F/housekeeping.json').exists()
    assert not list(root.rglob('failed.json'))
    assert common.read(pair/'F/day_001/outcome.json')['cars_sha256'] == common.read(pair/'D/day_001/outcome.json')['cars_sha256']


def test_pipe_recorder_preserves_tripinfo_and_lifts(tmp_path, monkeypatch):
    net = tiny(tmp_path)
    monkeypatch.setattr(run, 'ACTIVE_ROOT', tmp_path)
    attrs = []
    logs = []
    with run.attach():
        for day in (1,10):
            out = tmp_path / f'day_{day:03d}'
            out.mkdir()
            routes = out/'routes.rou.xml'
            routes.write_text('<routes><vType id="slow" maxSpeed="0.05" speedFactor="1" sigma="0"/><vehicle id="held" type="slow" depart="0"><route edges="in out"/></vehicle></routes>')
            command = run.build_command(str(net), routes, out, 0, 400, 300, 101001, 300)
            run.measured_sumo(command,out)
            with gzip.open(out/'tripinfo.xml.gz','rb') as stream:
                rows = [dict(r.attrib) for r in ET.parse(stream).getroot()]
                for row in rows:
                    row['devices'] = ' '.join(d for d in row['devices'].split() if not d.startswith('fcd_'))
                attrs.append(rows)
            logs.append((out/'sumo.log').read_text().count('Teleporting vehicle'))
    assert attrs[0] == attrs[1]
    assert logs[0] == logs[1]
    assert common.read(tmp_path/'day_010/standing.json') == ['held']
    assert (tmp_path/'day_010/stands.jsonl.gz').exists()
    assert not (tmp_path/'day_001/standing.json').exists()


def test_status_redacts_even_error_payloads(tmp_path):
    from city.micro.learn.sequences.status import status
    common.atomic(tmp_path/'lock.json', {'mode':'proof'})
    arm=tmp_path/'seed_101/F'
    arm.mkdir(parents=True)
    common.atomic(arm/'attempts.json', {'1':{'failures':[{'seconds':2,'error':'delay=123 lifts=999 unfinished=555 ratio=0.5'}]}})
    (arm/'days.jsonl').write_text(json.dumps({'day':1,'total_s':10,
        'delay':123,'lifts':999,'unfinished':555,'ratio':0.5})+'\n')
    common.atomic(arm/'blocked.json', {'reason':'delay=123 lifts=999'})
    common.atomic(arm/'waiting.json', {'reason':'unfinished=555 ratio=0.5'})
    common.atomic(tmp_path/'runtime.json', {'jobs':2})
    result=status(tmp_path)
    assert result['finished_mornings'] == 1
    assert result['hours_used'] == 12/3600
    assert result['expected_end_utc'] is not None
    assert result['sequences'][0]['side'] == 'F'
    assert any(p['reason'] == 'waiting for resources' for p in result['problems'])
    text=json.dumps(status(tmp_path))
    assert all(secret not in text for secret in ('delay','lifts','unfinished','ratio'))


def test_queue_entry_passes_live_owner_descriptor(tmp_path, monkeypatch):
    from city.micro.learn.sequences import reference
    root=tmp_path/'entry'
    monkeypatch.setenv('NUMBA_CACHE_DIR',str(tmp_path/'cache'))
    def configure(folder, inputs, proof, ref, net, maps):
        lock={'mode':'proof','maps_tried':1}
        common.atomic(folder/'lock.json',lock)
        return lock
    monkeypatch.setattr(reference,'configure',configure)
    monkeypatch.setattr(run,'prepare',lambda *args: None)
    monkeypatch.setattr(run,'check_pair',lambda *args: None)
    calls=[]
    def dispatch(folder,tasks,jobs,proof,fd):
        os.fstat(fd)
        calls.append((tasks,jobs,proof))
    monkeypatch.setattr(run,'dispatch',dispatch)
    run.queue(root,proof=True,jobs=2)
    assert calls == [([(101,'F'),(101,'D')],2,True)]
