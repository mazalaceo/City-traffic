"""No simulator, memory gate or process-idle requirement in these tests."""
import csv
import json
from common import HERE
from small_area import required_nodes,ANCHORS,LIMIT


def test_directed_corridor_includes_intermediate_nodes_not_dead_end_branches():
    roads={'a':('south','middle'), 'b':('middle','side_crossing'),
           'c':('side_crossing','north'), 'dead':('middle','dead_end')}
    nodes,witness=required_nodes(roads,('south','middle','north'))
    assert nodes=={'south','middle','side_crossing','north'}
    assert 'dead_end' not in witness
    assert witness['side_crossing']==['south','middle','side_crossing','north']


def test_actual_required_nodes_are_distinct_side_road_crossings_with_path_witnesses():
    r=json.loads((HERE/'evidence/round6_area.json').read_text())
    with (HERE/'evidence/round6_area.csv').open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==r['count']==21
    assert len({(row['x'],row['y']) for row in rows})==21
    roadends={}
    for row in rows:
        for edge in row['incoming'].split():roadends.setdefault(edge,{})['to']=row['node']
        for edge in row['outgoing'].split():roadends.setdefault(edge,{})['from']=row['node']
    graph={(v['from'],v['to']) for k,v in roadends.items() if k in r['corridor_edges']}
    assert len(graph)==len(r['corridor_edges'])
    for row in rows:
        assert row['type'] in ('priority','traffic_light')
        assert row['side_roads'] and not row['node'].startswith(':')
        route=row['witness'].split(' -> ')
        assert route[0] in ANCHORS and route[-1] in ANCHORS and route[0]!=route[-1]
        assert row['node'] in route and len(set(route))==len(route)
        assert all((a,b) in graph for a,b in zip(route,route[1:]))
        assert all(item.rsplit(':',1)[1]=='4' for item in row['corridor_lane_counts'].split())


def test_area_gate_stops_without_controller_or_cut_expansion_or_runs():
    r=json.loads((HERE/'evidence/round6_area.json').read_text())
    independently_enumerated=json.loads((HERE/'evidence/two_patch.json').read_text())
    assert r['ordinary_nodes']==independently_enumerated['affected_junctions']
    assert r['limit']==LIMIT==15 and r['count']>LIMIT and not r['admitted']
    assert r['controller_expansion'] is False and r['boundary_expansion'] is False
    assert r['new_vehicle_runs']==0
