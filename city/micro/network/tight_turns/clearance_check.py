"""A separate fine-step measurement for the shortest sampled internal path."""
import fcntl
import hashlib
import json
import math
import os
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from evidence import save
from inventory import HERE, Map, digest
from laboratory import connection
from run_tests import SUMO, memory, metrics, routes


def main():
    record = json.loads((HERE/'laboratories.json').read_text())[12]
    hashes = {v['sha256'] for v in record['variants'].values()}
    assert len(hashes)==1
    net = HERE/'maps'/record['variants']['base']['file']
    assert digest(net) in hashes
    m = Map(ET.parse(net).getroot())
    work = HERE/'work/clearance'; work.mkdir(exist_ok=True)
    folder = HERE/'clearance_runs'; folder.mkdir(exist_ok=True)
    code = {p:digest(HERE/p) for p in ('inventory.py','laboratory.py','run_tests.py','clearance_check.py')}
    version = subprocess.check_output([SUMO,'--version'],text=True).splitlines()[0]
    schema = json.loads((HERE/'schema_proof.json').read_text())
    fresh = resumed = 0
    with open(HERE/'work/simulation.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for gap in (2,4,8):
            for seed in range(61001,61021):
                for control in (True,False):
                    rou = work/'routes.xml'
                    count = routes(rou,record['row'],record['through'],gap,control)
                    assert digest(rou) == schema['routes'][f'12_{gap}_{control}']
                    paths = {k:work/(k+'.xml') for k in ('fcd','trips','collisions')}
                    def travel(c):
                        names = [c.get('from')+'_'+c.get('fromLane')]+m.path(c)[0]+[c.get('to')+'_'+c.get('toLane')]
                        return sum(float(m.lanes[v].get('length'))/float(m.lanes[v].get('speed')) for v in names)
                    through = next(c for c in m.connections if c.attrib==record['through'])
                    end = math.ceil(120+travel(through)+travel(connection(m,record['row'])))
                    command = [SUMO,'-n',str(net),'-r',str(rou),'--seed',str(seed),'--end',str(end),
                               '--step-length','0.05','--threads','1','--time-to-teleport','-1',
                               '--collision.action','warn','--collision.check-junctions','true',
                               '--fcd-output',str(paths['fcd']),'--tripinfo-output',str(paths['trips']),
                               '--tripinfo-output.write-unfinished','true','--tripinfo-output.write-undeparted','true',
                               '--collision-output',str(paths['collisions']),'--no-step-log','true',
                               '--duration-log.disable','true','--xml-validation','local',
                               '--xml-validation.net','local','--xml-validation.routes','local']
                    inputs = dict(map_sha256=digest(net),routes_sha256=digest(rou),code_sha256=code,
                                  sumo_version=version,command=command)
                    fingerprint = hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()
                    target = folder/f'{gap}_{seed}_{"control" if control else "turn"}.json'
                    if target.exists():
                        if json.loads(target.read_text())['fingerprint'] != fingerprint:
                            raise ValueError('stale fine-step result: '+target.name)
                        resumed += 1
                        continue
                    available = memory()
                    begin = time.monotonic()
                    run = subprocess.run(command,capture_output=True,text=True,timeout=1200,
                                         env={**os.environ,'SUMO_HOME':str(Path(SUMO).parent.parent),
                                              'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'})
                    if run.returncode:
                        raise RuntimeError(run.stderr)
                    result = metrics(**paths,m=m,row=record['row'],through=record['through'])
                    # The common parser counts frames; this grid has a different interval.
                    result['stopped_intrusion_s'] = round(result['stopped_intrusion_frames']*0.05,3)
                    result.update(case=12,mode='base',gap_s=gap,seed=seed,control=control,step_s=0.05,
                                  scheduled=count,inputs=inputs,fingerprint=fingerprint,
                                  wall_s=round(time.monotonic()-begin,3),
                                  available_memory_mb=available,sumo_stderr=run.stderr,
                                  status='SOFTWARE TEST; ASSUMED extra fine-step measurement; primary verdict unchanged')
                    relative = str(target.relative_to(HERE))
                    save(relative,result)
                    fresh += 1
        all_rows = [json.loads(p.read_text()) for p in sorted(folder.glob('*.json'))]
        turning = [r for r in all_rows if not r['control']]
        controls = [r for r in all_rows if r['control']]
        clear = [r['clearance_s'] for r in turning if r['clearance_s'] is not None]
        summary = dict(status='SOFTWARE TEST; separate 0.05 s measurement',runs=len(all_rows),
                       turning_clearances_observed=len(clear),expected_turning_clearances=60,
                       clearance_min_s=min(clear),clearance_max_s=max(clear),
                       control_collisions=sum(r['collision_count'] for r in controls),
                       unfinished_runs=sum(r['finished']!=r['scheduled'] for r in all_rows),
                       turning_body_overlap_runs=sum(r['overlap_frames']>0 for r in turning),
                       max_run_wall_s=max(r['wall_s'] for r in all_rows),
                       turning_collision_events=sum(r['collision_count'] for r in turning))
        save('clearance_summary.json',summary)
        print(json.dumps(summary,indent=2))
        print(f'fine-step saved {fresh}, resumed {resumed}')


if __name__=='__main__':
    main()
