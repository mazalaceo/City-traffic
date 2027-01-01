"""Structural and accounting regression tests; no city demand run."""
import gzip
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study


@pytest.fixture
def source():
    path = study.EVIDENCE / 'source.local.xml'
    if not path.exists():
        pytest.fail('Missing supplied source cut-out fixture')
    return ET.parse(path).getroot()


@pytest.mark.parametrize('case', study.CASES)
def test_all_programs_and_paths(source, tmp_path, case):
    root = study.modify(source, case)
    path = tmp_path / 'net.xml'
    study.write_xml(path, root)
    assert study.static_check(source, root, path, case)['surviving_paths_identical']
    if case.startswith('ARROW_'):
        light = root.find('tlLogic')
        arrow = light[2]
        assert float(arrow.get('duration')) == int(case.split('_')[1])
        assert {i for i, c in enumerate(arrow.get('state')) if c == 'G'} == {8, 12, 13}
        assert light[3].get('state')[8] == 'y'
        assert all(p.get('state')[8] == 'r' for i, p in enumerate(light) if i not in (2, 3))


def test_ban_request_rows_and_columns(source):
    banned = study.modify(source, 'BAN_KEEP')
    before = source.find("junction[@id='1653176512']").findall('request')
    after = banned.find("junction[@id='1653176512']").findall('request')
    assert len(after) == 8
    for a, b in zip(before, after):
        for field in ('foes', 'response'):
            assert a.get(field)[::-1][:8] == b.get(field)[::-1]
    assert ET.tostring(banned) == ET.tostring(study.modify(source, 'BAN_REUSE'))


def test_conflicting_arrow_rejected(source, tmp_path):
    changed = study.modify(source, 'ARROW_8')
    light = changed.find('tlLogic')
    state = list(light[2].get('state'))
    state[1] = 'G'
    light[2].set('state', ''.join(state))
    path = tmp_path / 'bad.xml'
    study.write_xml(path, changed)
    with pytest.raises(ValueError, match='Signal gate'):
        study.static_check(source, changed, path, 'ARROW_8')


def test_speed_or_geometry_change_rejected(source, tmp_path):
    changed = study.modify(source, 'ARROW_8')
    changed.find('edge/lane').set('speed', '99')
    path = tmp_path / 'bad.xml'
    study.write_xml(path, changed)
    with pytest.raises(ValueError, match='geometry or speed'):
        study.static_check(source, changed, path, 'ARROW_8')


def test_original_bytes_preserved(tmp_path):
    src = tmp_path / 'source.xml.gz'
    text = '<net version="1.20">\n\n    <edge id="a" from="x" to="y">\n        <lane id="a_0" index="0" length="3" speed="1" shape="0,0 3,0"/>\n    </edge>\n\n    <junction id="x" type="dead_end"/>\n</net>\n'
    with gzip.open(src, 'wt') as f:
        f.write(text)
    target = tmp_path / 'new.xml.gz'
    result = study.materialize(src, target, {('junction', 'x'): '<junction id="x" type="priority" />'})
    assert result['outside_bytes_identical']
    with gzip.open(target, 'rt') as f:
        assert f.read().split('    <junction')[0] == text.split('    <junction')[0]
    with pytest.raises(ValueError, match='missing'):
        study.materialize(src, target, {('junction', 'missing'): None})


def test_unfinished_and_outside_delay_bounds():
    cars = {v: ET.fromstring(f'<vehicle id="{v}" depart="10"><route edges="a b"/></vehicle>') for v in ('done', 'outside')}
    trips = {'done': ET.Element('tripinfo', arrival='50', vaporized=''),
             'outside': ET.Element('tripinfo', arrival='-1', vaporized='')}
    got = study.cohort_metrics(cars, trips, {'a': 10, 'b': 10}, 100, set(cars))
    assert got == dict(n=2, delay_lower_s=45, elapsed_lower_s=65, unfinished=1, upper_unbounded=True)


def test_block_order_is_matched_and_balanced():
    order = study.blocks_order()
    assert len(order) == len(set(order)) == 60
    assert order[:2] == [('D', 42, 16, 0), ('N', 42, 16, 0)]
    for d, n in zip(order[::2], order[1::2]):
        assert d[1:] == n[1:]


def test_saved_external_byte_proof():
    built = json.loads((study.EVIDENCE / 'build.json').read_text())
    assert built['exclusive_green_freed_s'] == 0
    assert all(r['outside_bytes_identical'] for r in built['cases'].values())


def test_filtered_recording_keeps_internal_lanes(source, tmp_path):
    net = tmp_path / 'net.xml'
    study.write_xml(net, source)
    routes = tmp_path / 'routes.xml'
    routes.write_text('<routes><vehicle id="one" depart="0" departLane="1"><route '
                      'edges="356298472 356298468 134370583"/></vehicle></routes>')
    edges = tmp_path / 'edges.txt'
    edges.write_text('\n'.join(e.get('id') for e in source.findall('edge')) + '\n')
    output = tmp_path / 'fcd.xml'
    command = [str(study.BIN / 'sumo'), '-n', str(net), '-r', str(routes), '--end', '180',
               '--seed', '42', '--threads', '1', '--time-to-teleport', '-1', '--no-step-log', 'true',
               '--fcd-output', str(output), '--fcd-output.filter-edges.input-file', str(edges)]
    done = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    lanes = {v.get('lane') for v in ET.parse(output).iter('vehicle')}
    assert any(l.startswith(':1653176512_') for l in lanes)
    assert any(l.startswith(':200778676_') for l in lanes)


def test_restart_rejects_changed_schedule(tmp_path, monkeypatch):
    work, evidence = tmp_path / 'work', tmp_path / 'evidence'
    work.mkdir()
    evidence.mkdir()
    monkeypatch.setattr(study, 'WORK', work)
    monkeypatch.setattr(study, 'EVIDENCE', evidence)
    data = tmp_path / 'data'
    day = data / 'learned/D_s42/day_016'
    day.mkdir(parents=True)
    (day / 'tripinfo.xml').write_text('<!-- <sumoConfiguration><time><seed value="42016"/>'
        '<end value="5399"/><time-to-teleport value="300"/></time></sumoConfiguration> -->')
    route = day / 'routes.rou.xml'
    route.write_text('original schedule')
    net = work / 'PERMISSIVE.net.xml.gz'
    net.write_text('original map')
    fingerprint = dict(net=study.checksum(net), routes=study.checksum(route), original=study.checksum(route),
                       code=study.checksum(Path(study.__file__)), seed=42016, end=5399.0)
    record = evidence / 'city_D_42_16_0_PERMISSIVE.json'
    study.save(record, dict(fingerprint=fingerprint, checkpoint='complete'))
    assert study.run_one(data, ('D', 42, 16, 0), 'PERMISSIVE', 'city')['checkpoint'] == 'complete'
    route.write_text('same car but different departure')
    with pytest.raises(ValueError, match='Resume inputs or code differ'):
        study.run_one(data, ('D', 42, 16, 0), 'PERMISSIVE', 'city')
