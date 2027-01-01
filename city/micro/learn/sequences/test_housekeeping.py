"""Housekeeping does not manufacture failed simulation observations."""
import signal
import time
import pytest
from city.micro.learn.sequences import common, run


def test_wall_limit_is_housekeeping():
    with pytest.raises(common.ResourceShortage, match='3 hour'):
        with run.deadline(1):
            time.sleep(2)


def test_signal9_retries_are_bounded_and_recorded(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(run.signal, 'signal', lambda *args: None)
    monkeypatch.setattr(run, 'checked', lambda *args, **kwargs: {})
    def killed(root, seed, side, lock, **kwargs):
        calls.append(1)
        run.note_kill(tmp_path/'seed_101/F', 1, 'SUMO killed by signal 9')
        raise run.KilledWorker('signal 9')
    monkeypatch.setattr(run, 'sequence', killed)
    run.worker(tmp_path, 101, 'F', True)
    assert len(calls) == 5
    assert len(common.read(tmp_path/'seed_101/F/housekeeping.json')) == 5
    assert not (tmp_path/'seed_101/F/failed.json').exists()
    assert (tmp_path/'seed_101/F/blocked.json').exists()


def test_queue_lock_refuses_judgement(tmp_path):
    from city.micro.compare.method1 import judge
    with common.writer(tmp_path):
        with pytest.raises(ValueError, match='another sequence tool'):
            judge(tmp_path)


def test_changed_road_names_refused_before_freeze(tmp_path):
    from city.micro.learn.sequences.reference import configure
    old, new = tmp_path/'old.xml', tmp_path/'new.xml'
    old.write_text('<net><edge id="a"/></net>')
    new.write_text('<net><edge id="b"/></net>')
    with pytest.raises(ValueError, match='same ordinary road names'):
        configure(tmp_path/'result', {'net_D':old}, False, None, new, 2)


def test_waiting_suspends_compute_deadline(tmp_path, monkeypatch):
    calls, sleeps = [], []
    monkeypatch.setattr(run.signal, 'alarm', lambda n: calls.append(n) or (5 if n == 0 else 0))
    monkeypatch.setattr(run.time, 'sleep', lambda n: sleeps.append(n))
    def resources(root):
        if not sleeps:
            raise common.ResourceShortage('low memory')
        return {'available_memory_mb':5000}
    monkeypatch.setattr(run, 'resources', resources)
    run.wait_resources(tmp_path,tmp_path)
    assert sleeps == [30]
    assert calls == [0,5]


def test_reference_metadata_survives_stop_after_initial_lock(tmp_path, monkeypatch):
    from city.micro.learn.sequences import reference
    source=tmp_path/'source'
    source.write_text('unchanged')
    origin=tmp_path/'reference'
    common.atomic(origin/'lock.json',{})
    common.atomic(origin/'result.json',{})
    inputs={key:source for key in ('net_F','net_D','full_F','full_D','translation')}
    monkeypatch.setattr(reference,'validate_reference',lambda root: {
        'maps_tried':1,'files':{},'inputs':{k:str(v) for k,v in inputs.items()}})
    monkeypatch.setattr(common,'METHOD',source)
    monkeypatch.setattr(common,'binary',lambda:source)
    monkeypatch.setattr(common,'code_files',lambda:[])
    original=common.atomic
    def stopped(path,value):
        original(path,value)
        raise RuntimeError('stop immediately after first lock commit')
    monkeypatch.setattr(common,'atomic',stopped)
    target=tmp_path/'target'
    with pytest.raises(RuntimeError,match='first lock commit'):
        reference.configure(target,inputs,False,origin,None,2)
    lock=common.checked(target)
    assert lock['maps_tried'] == 2
    assert lock['reference'] == str(origin)
    assert lock['reference_result_sha256'] == common.digest(origin/'result.json')


def test_storage_scan_allows_another_arm_to_remove_raw_files(tmp_path, monkeypatch):
    kept, removed = tmp_path/'kept', tmp_path/'removed'
    kept.write_bytes(b'keep')
    removed.write_bytes(b'raw')
    def changing_files(path, pattern):
        yield kept
        removed.unlink()
        yield removed
    monkeypatch.setattr(common.Path,'rglob',changing_files)
    assert common.size(tmp_path) == 4


@pytest.mark.parametrize('text', [None,'Simulation ended at time: 100.00.',
    'Simulation ended at time: 5399.00.\nError: failed'])
def test_missing_or_invalid_logs_are_output_crashes(tmp_path,text):
    if text is not None:
        (tmp_path/'sumo.log').write_text(text)
    with pytest.raises(run.SimulationCrash):
        run.checked_log(tmp_path,5399)


@pytest.mark.parametrize('engine,observer,text,error', [
    (-9,1,'',run.KilledWorker),
    (-13,-9,'',run.KilledWorker),
    (1,None,'bad_alloc',common.ResourceShortage),
    (1,None,'No space left on device',common.ResourceShortage),
    (1,None,'fatal',run.SimulationCrash),
    (0,1,'',run.SimulationCrash),
])
def test_exit_classification(engine,observer,text,error):
    with pytest.raises(error):
        run.check_exit(engine,observer,text)
