"""VERIFIED small-map regression tests; no external data or simulators."""
import copy
import gzip
import json
from pathlib import Path
import pytest
from common import EVIDENCE, digest
from patch import allocate, apply, geometry, programme, prove, validate, divided_geometry


def sample():
    site = next(s for s in json.loads((EVIDENCE / 'sites.json').read_text()) if s['id'] == 'R16')
    net = EVIDENCE / 'R16.net.xml.gz'
    return net, geometry(net, site)


@pytest.mark.parametrize('kind', ['rule', 'alternative'])
def test_strict_patch_rejects_a_road_speed_change(tmp_path, kind):
    net, g = sample()
    p = dict(geometry=g, programme=programme(g, kind), kind=kind)
    out = tmp_path / 'light.net.xml.gz'
    proof = apply(net, out, [p])
    assert proof['passed'] and proof['controllers_added'] == 1
    assert proof['source_content_sha256'] == digest(net, True)
    with gzip.open(out, 'rt') as stream:
        text = stream.read()
    text = text.replace('speed="16.67"', 'speed="16.68"', 1)
    with gzip.open(out, 'wt') as stream:
        stream.write(text)
    with pytest.raises(ValueError, match='Byte proof'):
        prove(net, out, [p])


def test_conflicting_priority_greens_cannot_pass():
    _, g = sample()
    phases = programme(g, 'rule')['phases']
    bad = copy.deepcopy(phases)
    bad[0]['state'] = 'G' * len(g['turns'])
    bad[1]['state'] = 'y' * len(g['turns'])
    with pytest.raises(ValueError, match='Conflicting priority'):
        validate(g, bad)


@pytest.mark.parametrize('mutation', ['unserved', 'yellow', 'clearing', 'cycle'])
def test_missing_service_or_transition_cannot_pass(mutation):
    _, g = sample()
    phases = copy.deepcopy(programme(g, 'rule')['phases'])
    if mutation == 'unserved':
        for p in phases:
            p['state'] = 'r' + p['state'][1:]
    elif mutation == 'yellow':
        phases[1]['state'] = phases[0]['state']
    elif mutation == 'clearing':
        phases[2]['duration'] -= 1
        phases[0]['duration'] += 1
    else:
        phases[0]['duration'] += 1
    with pytest.raises(ValueError):
        validate(g, phases)


def test_lane_weights_and_impossible_cycle():
    assert allocate(70, [2, 3]) == [28, 42]
    assert allocate(5, [1, 1, 1]) == [2, 2, 1]
    with pytest.raises(ValueError):
        allocate(2, [1, 1, 1])


def test_multipart_shares_one_clock_but_refuses_a_connector():
    import xml.etree.ElementTree as ET
    site = next(s for s in json.loads((EVIDENCE / 'sites.json').read_text()) if s['id'] == 'R40')
    net = EVIDENCE / 'R40.net.xml.gz'
    g = geometry(net, site)
    assert g['nodes'] == site['nodes'] and g['node'] == 'provisional_R40'
    assert g['internal_red_gates'] == 0 and not g['connectors']
    with gzip.open(net, 'rb') as stream:
        root = ET.parse(stream).getroot()
    ET.SubElement(root, 'edge', id='connector', **{'from':site['nodes'][0], 'to':site['nodes'][1]})
    with pytest.raises(ValueError, match='joint path/gate proof'):
        divided_geometry(net, site, root)


def test_every_prepared_phase_passes_without_private_data():
    for path in EVIDENCE.glob('*_patch.json'):
        descriptor = json.loads(path.read_text())
        for kind in ('rule', 'alternative'):
            if descriptor.get(kind, {}).get('passed'):
                validate(descriptor['geometry'], descriptor[kind]['patch']['programme']['phases'])


def test_kept_exact_coverage_includes_every_exit_lane():
    records = json.loads((EVIDENCE / 'exact_paths.json').read_text())
    expected = set()
    for path in EVIDENCE.glob('*_patch.json'):
        descriptor = json.loads(path.read_text())
        site = descriptor['site']['id']
        g = descriptor['geometry']
        for kind in ('none', 'rule', 'alternative'):
            if kind != 'none' and not descriptor.get(kind, {}).get('passed'):
                continue
            key = site + '_' + kind
            expected.add(key)
            result = records[key]
            assert result['passed'] and len(result['paths']) == len(g['turns'])
            for row in result['paths']:
                movement = g['turns'][int(row['id'][1:])]
                assert row['chosen_via'] == movement['via']
                assert row['chosen_to'] == movement['to'] + '_' + movement['toLane']
                assert row['waiting_to_enter_departDelay_s'] >= 0
                assert row['delay_on_road_timeLoss_s'] >= 0
    assert set(records) == expected
