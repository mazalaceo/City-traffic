"""All variants must keep every unrelated rule and path."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from inventory import HERE, Map, digest
from laboratory import body, connection, path_body, request_index, ribbon, structure

RECORDS = json.loads((HERE/'laboratories.json').read_text())


@pytest.mark.parametrize('record', RECORDS, ids=lambda r:str(r['case']))
def test_no_other_road_turn_or_priority_changes(record):
    base = ET.parse(HERE/'maps'/record['variants']['base']['file']).getroot()
    bm = Map(base)
    target = connection(bm,record['row'])
    target_lanes,_ = bm.path(target)
    for mode,info in record['variants'].items():
        path = HERE/'maps'/info['file']
        assert digest(path) == info['sha256']
        root = ET.parse(path).getroot()
        structure(base,root,record['row'],mode)
        changed = Map(root)
        new_target_lanes,_ = changed.path(connection(changed,record['row']))
        for name in new_target_lanes:
            assert {k:v for k,v in changed.lanes[name].attrib.items() if k not in ('shape','length')} == {
                k:v for k,v in bm.lanes[name].attrib.items() if k not in ('shape','length')}
        if mode=='before' and len(target_lanes)==2:
            assert len({bm.lanes[name].get('speed') for name in target_lanes}) == 1
            assert len({float(bm.lanes[name].get('width','3.2')) for name in target_lanes}) == 1
        for name,node in bm.junctions.items():
            if name == record['row']['junction']:
                continue
            if name == target_lanes[-1] and len(target_lanes) == 2:
                if mode == 'before':
                    assert name not in changed.junctions
                    continue
                if mode == 'move':
                    expected = {k:v for k,v in node.attrib.items() if k not in ('x','y')}
                    assert expected == {k:v for k,v in changed.junctions[name].attrib.items() if k not in ('x','y')}
                    continue
            expected = dict(node.attrib)
            if mode == 'before' and len(target_lanes) == 2:
                for key in ('intLanes','incLanes'):
                    if key in expected:
                        expected[key] = ' '.join(dict.fromkeys(target_lanes[0] if x==target_lanes[1] else x for x in expected[key].split()))
            assert changed.junctions[name].attrib == expected


def test_named_foe_and_yield_bits_are_present():
    r = RECORDS[-1]
    assert r['through_index'] == 1 and r['turn_index'] == 11
    assert r['through_foe_turn'] == '1'
    assert r['turn_yields_through'] == '1'


def test_static_body_uses_the_approach_under_the_car():
    r = RECORDS[-1]
    m = Map(ET.parse(HERE/'maps/20_base.net.xml').getroot())
    c = connection(m,r['row'])
    through = next(x for x in m.connections if x.attrib == r['through'])
    area = path_body(m,c,1.58).intersection(ribbon(m,through)).area
    assert area == pytest.approx(0.84191,abs=0.02)
    # The local northward tangent misses part of the rectangle SUMO displays.
    tangent_area = body(32968.57,25877.86,11.38).intersection(ribbon(m,through)).area
    assert area > tangent_area
