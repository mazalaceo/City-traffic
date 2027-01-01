"""Local redraw tests start no simulations and inspect no other processes."""
import gzip
import json
import xml.etree.ElementTree as ET
from common import HERE,points
from local_checks import blend_chain,preserve_outer


def test_blend_crosses_zero_length_cut_connector_and_fades_at_five_metres():
    connector=ET.Element('lane',shape='0,0 0,0',length='.1')
    road=ET.Element('lane',shape='0,0 10,0',length='10')
    blend_chain([connector,road],(0,1),True)
    assert points(connector.get('shape'))==[(0,1),(0,1)]
    assert points(road.get('shape'))==[(0,1),(5,0),(10,0)]
    assert road.get('length')=='10'


def test_outer_stored_length_partition_uses_actual_lane_projection():
    old=ET.fromstring('<edge id="x" from="a" to="b" shape="0,0 100,0"><lane id="x_0" length="80" shape="10,0 90,0"/></edge>')
    result=preserve_outer(old,dict(point=[50,0],incoming=True,distance_m=50,node='cut',custom_length=True))
    assert points(result.find('lane').get('shape'))==[(10,0),(50,0)]
    assert float(result.find('lane').get('length'))==40
    assert old.find('lane').get('length')=='80'


def test_approved_area_and_gate_proofs_are_complete():
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:area=json.load(f)
    approved=json.loads((HERE/'evidence/round6_area.json').read_text())
    assert area['core']==approved['ordinary_nodes'] and len(area['core'])==21
    assert len(area['splits'])==22 and len(area['short_boundaries'])==21
    assert all(min(r['from_start_m'],r['to_end_m'])>=8 for r in area['splits'])
    checks=json.loads((HERE/'evidence/local_checks.json').read_text())
    assert checks['admitted'] and all(checks['gates'].values())
    assert checks['old_links']==checks['new_links']==176
    priority=json.loads((HERE/'evidence/local_priority.json').read_text())
    assert area['explicit_prohibitions'] and not priority['restored']['differences']
    proof=json.loads((HERE/'evidence/local_bytes.json').read_text())
    assert proof['independently_verified']


def test_boundary_origins_and_destinations_use_distinct_route_ends(tmp_path,monkeypatch):
    import local_runs
    monkeypatch.setattr(local_runs,'WORK',tmp_path)
    monkeypatch.setattr(local_runs,'make',lambda demand:None)
    (tmp_path/'before.net.xml').write_text('<net><edge id="x"><lane length="100"/></edge></net>')
    (tmp_path/'control.net.xml').write_text('<net><edge id="x.redraw"><lane length="60"/></edge><edge id="x"><lane length="40"/></edge></net>')
    (tmp_path/'toy.rou.xml').write_text('<routes><vehicle id="across" departPos="20" arrivalPos="80"><route edges="x"/></vehicle><vehicle id="inside" departPos="20" arrivalPos="40"><route edges="x"/></vehicle><vehicle id="outside" departPos="80" arrivalPos="90"><route edges="x"/></vehicle></routes>')
    local_runs.routes('toy',dict(splits=[dict(edge='x',inner='x.redraw',incoming=False)]))
    vehicles={v.get('id'):v for v in ET.parse(tmp_path/'toy.control.rou.xml').getroot().findall('vehicle')}
    assert vehicles['across'].find('route').get('edges')=='x.redraw x'
    assert vehicles['across'].get('departPos')=='20' and float(vehicles['across'].get('arrivalPos'))==20
    assert vehicles['inside'].find('route').get('edges')=='x.redraw'
    assert float(vehicles['inside'].get('arrivalPos'))==40
    assert vehicles['outside'].find('route').get('edges')=='x'
    assert float(vehicles['outside'].get('departPos'))==20 and float(vehicles['outside'].get('arrivalPos'))==30
