"""Boundary and restart checks; all generated files stay in the owned folder."""
import io
import json

import pytest

from counter import HERE, PipeReader, execute, pipe_events
from validate import equal_trips, run_case, build_tiny


def feed(tmp_path, frames, end):
    raw = tmp_path/'raw.tsv'
    with raw.open('w') as stream:
        reader = PipeReader(stream, 0, end)
        reader.parser.Parse(('<fcd-export>' + frames + '</fcd-export>').encode(), False)
        reader.finish()
    return raw


def test_threshold_road_change_and_two_stands(tmp_path):
    frames = ''.join(f'<timestep time="{t}"><vehicle id="a" speed="{0.1 if t == 301 else 0.05}" '
                     f'lane="{("road_with_underlines" if t < 150 else "next")}_0"/></timestep>'
                     for t in range(603))
    raw = feed(tmp_path, frames, 603)
    log = tmp_path/'log'
    log.write_text('')
    result = pipe_events(raw, log, {'a': {'arrival':'-1'}})
    assert [(r['start'],r['end'],r['ended_by']) for r in result] == [
        (0,300,'drove on'), (302,602,'end of window')]
    assert result[0]['road_start'] == 'road_with_underlines'
    assert result[0]['road_end'] == 'next'


def test_instant_lift_splits_one_road(tmp_path):
    frames = ''.join(f'<timestep time="{t}"><vehicle id="a" speed="0" lane="e_0"/></timestep>'
                     for t in range(702))
    raw = feed(tmp_path, frames, 702)
    log = tmp_path/'log'
    log.write_text("Teleporting vehicle 'a'; waited too long (jam), lane='e_0', time=350.00.\n")
    result = pipe_events(raw, log, {'a': {'arrival':'-1'}})
    assert [(r['start'],r['end'],r['ended_by']) for r in result] == [
        (0,349,'lifted'), (350,701,'end of window')]


def test_short_spans_cannot_be_joined_across_lift(tmp_path):
    frames = ''.join(f'<timestep time="{t}"><vehicle id="a" speed="0" lane="e_0"/></timestep>'
                     for t in range(301))
    raw = feed(tmp_path, frames, 301)
    log = tmp_path/'log'
    log.write_text("Teleporting vehicle 'a'; time=150.00.\n")
    assert pipe_events(raw, log, {'a': {'arrival':'-1'}}) == []


def test_missing_frame_and_truncation_rejected():
    for text, end in [('<fcd-export><timestep time="1"/></fcd-export>',2),
                      ('<fcd-export><timestep time="0"/></fcd-export>',2)]:
        reader = PipeReader(io.StringIO(),0,end)
        with pytest.raises(ValueError):
            reader.parser.Parse(text.encode(),False)
            reader.finish()


def test_duplicate_car_and_bad_speed_rejected():
    for cars in ['<vehicle id="a" speed="nan" lane="e_0"/>',
                 '<vehicle id="a" speed="0" lane="e_0"/>'*2]:
        reader = PipeReader(io.StringIO(),0,1)
        with pytest.raises(ValueError):
            reader.parser.Parse(f'<fcd-export><timestep time="0">{cars}</timestep></fcd-export>'.encode(),False)


def test_end_requires_301_samples(tmp_path):
    frames = ''.join(f'<timestep time="{t}"><vehicle id="a" speed="0" lane="e_0"/></timestep>'
                     for t in range(300))
    raw = feed(tmp_path, frames,300)
    log = tmp_path/'log'
    log.write_text('')
    assert pipe_events(raw,log,{'a':{'arrival':'-1'}}) == []


def test_tiny_both_methods_and_resume(tmp_path):
    net,routes,end = build_tiny(tmp_path/'input')
    run_case('tiny',net,routes,end,42,300,tmp_path/'runs')
    before = (tmp_path/'runs/libsumo/result.json').read_bytes()
    run_case('tiny',net,routes,end,42,300,tmp_path/'runs')
    assert (tmp_path/'runs/libsumo/result.json').read_bytes() == before
    path = tmp_path/'runs/libsumo/result.json'
    partial = json.loads(path.read_text())
    partial.pop('inputs')
    path.write_text(json.dumps(partial))
    run_case('tiny',net,routes,end,42,300,tmp_path/'runs')
    (tmp_path/'runs/libsumo/stands.jsonl').write_text('changed')
    with pytest.raises(ValueError,match='completed output changed'):
        run_case('tiny',net,routes,end,42,300,tmp_path/'runs')


def test_partial_run_restarts_and_failure_is_not_complete(tmp_path):
    net,routes,end = build_tiny(tmp_path/'input')
    folder = tmp_path/'run'
    folder.mkdir()
    (folder/'spans.tsv').write_text('partial')
    from counter import sumo_command
    from runner import run_sumo
    elapsed = run_sumo(net,routes,folder,0,end,300,42,300)
    result = json.loads((folder/'result.json').read_text())
    assert result['stand300'] == 32
    assert run_sumo(net,routes,folder,0,end,300,42,300) == elapsed
    with pytest.raises(ValueError,match='inputs changed'):
        run_sumo(net,routes,folder,0,end,300,43,300)
    assert not (folder/'spans.tsv').exists()
    failed = tmp_path/'failure'
    failed.mkdir()
    bad = sumo_command(net,tmp_path/'missing.xml',failed,0,end,300,42,300)
    with pytest.raises(RuntimeError,match='SUMO failed'):
        execute(bad,failed,0,end)
    assert not (failed/'result.json').exists()


def test_time_changes_fail_comparison(tmp_path):
    a,b = tmp_path/'a.xml',tmp_path/'b.xml'
    a.write_text('<tripinfos><tripinfo id="v" duration="1" timeLoss="0.12"/></tripinfos>')
    b.write_text('<tripinfos><tripinfo id="v" duration="1.001" timeLoss="0.12"/></tripinfos>')
    with pytest.raises(AssertionError,match='trip differs'):
        equal_trips(a,b,source_precision=True)


def test_library_does_not_count_exact_threshold(tmp_path):
    net,routes,_ = build_tiny(tmp_path/'input')
    routes.write_text('<routes><vType id="border" maxSpeed="0.1" sigma="0" speedFactor="1"/>'
                      '<vehicle id="border" type="border" depart="0" departSpeed="0.1">'
                      '<route edges="twice"/></vehicle></routes>')
    folder = tmp_path/'threshold'
    folder.mkdir()
    from counter import sumo_command
    command = sumo_command(net,routes,folder,0,401,300,42,300) + ['--precision','17']
    result = execute(command,folder,0,401)
    assert result['stand300'] == 0
    assert result['lifts'] == 1
    control = tmp_path/'control'
    control.mkdir()
    command = sumo_command(net,routes,control,0,401,300,42,300) + [
        '--precision','17','--fcd-output',str(control/'fcd.xml.gz')]
    normal = execute(command,control,0,401,method='plain')
    assert normal['lifts'] == result['lifts']
    assert equal_trips(folder/'tripinfo.xml',control/'tripinfo.xml') == 1
    import gzip
    import xml.etree.ElementTree as ET
    with gzip.open(control/'fcd.xml.gz','rb') as stream:
        speeds = [float(item.get('speed')) for _,item in ET.iterparse(stream) if item.tag=='vehicle']
    assert len(speeds) >= 301 and set(speeds) == {.1}


def test_watchdog_stops_only_its_owned_child(tmp_path):
    import sys
    with pytest.raises(TimeoutError,match='wall-clock limit'):
        execute([sys.executable,'-c','import time; time.sleep(2)'],tmp_path/'timeout',
                0,1,method='plain',timeout=.05)
    assert not (tmp_path/'timeout/result.json').exists()


def test_source_time_strings_and_float_fields_round_differently(tmp_path):
    a,b = tmp_path/'source.xml',tmp_path/'high.xml'
    a.write_text('<tripinfos><tripinfo id="v" duration="10" timeLoss="12.39" speedFactor="1.12"/></tripinfos>')
    b.write_text('<tripinfos><tripinfo id="v" duration="10" timeLoss="12.385" speedFactor="1.12500000000000000"/></tripinfos>')
    assert equal_trips(a,b,source_precision=True) == 1
    b.write_text(b.read_text().replace('12.385','12.384'))
    with pytest.raises(AssertionError,match='timeLoss'):
        equal_trips(a,b,source_precision=True)
