"""Small geometry and permission checks; no simulator."""
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import HERE, Map, minimum_radius, passenger, route_uses, tangent


def test_radius_and_headings():
    assert minimum_radius([(1,0),(0,1),(-1,0)]) == pytest.approx(1)
    assert math.isinf(minimum_radius([(0,0),(1,0),(2,0)]))
    assert tangent([(0,0),(0,0),(2,0)]) == (1,0)
    assert tangent([(0,0),(0,2),(0,2)],True) == (0,1)


@pytest.mark.parametrize('attrs,expected', [({},True),({'allow':'bus'},False),
                         ({'allow':'passenger bus'},True),({'disallow':'all'},False),
                         ({'disallow':'passenger'},False),({'disallow':'tram'},True)])
def test_passenger_permissions(attrs, expected):
    assert passenger(ET.Element('lane',attrs)) == expected


def test_route_counts_occurrences_without_inventing_lane_choices(tmp_path):
    p = tmp_path/'routes.xml'
    p.write_text('<routes><vehicle id="a"><route edges="x y x y"/></vehicle>'
                 '<vehicle id="b"><route edges="x y"/></vehicle></routes>')
    counts,n = route_uses(p)
    assert n == 2 and counts[('x','y')] == 3 and counts[('y','x')] == 1


def test_sample_is_twenty_plus_named_and_has_no_substitution():
    sample = json.loads((HERE/'sample.json').read_text())
    assert len(sample) == 21
    assert all(r['kind']=='b' and r['edge_pair_uses'] > 0 for r in sample)
    assert len({(r['from_edge'],r['to_edge'],r['from_lane'],r['to_lane']) for r in sample}) == 21
    assert sample[-1]['junction'] == '13912743044'


def test_internal_path_keeps_both_sides_of_a_waiting_point():
    root = ET.parse(HERE/'maps/20_base.net.xml').getroot()
    m = Map(root)
    c = next(c for c in m.connections if c.get('from')=='-1526720477~4' and c.get('to')=='1000000016535#1')
    lanes,shape = m.path(c)
    assert lanes == [':13912743044_11_0',':13912743044_13_0']
    assert sum(float(m.lanes[l].get('length')) for l in lanes) == pytest.approx(4.71)
    assert shape[1] == (32968.59,25877.96)
