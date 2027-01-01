"""Independent regressions for the complete-area method and control gates."""
import csv
import gzip
import json
import xml.etree.ElementTree as ET
from common import HERE,points
from redraw import split_index,region,length
from redraw_check import preserve_outer
from geometry import geometry_gaps


def test_split_uses_existing_point_with_thirty_metres_both_sides():
    ps=[(0,0),(29,0),(30,0),(50,0),(80,0),(100,0)]
    k=split_index(ps)
    assert ps[k]==(50,0)
    assert min(length(ps[:k+1]),length(ps[k:]))>=30
    assert split_index([(0,0),(29,0),(100,0)]) is None
    assert split_index([]) is None


def test_short_road_expands_area_and_keeps_shared_controller():
    def edge(i,a,b,shape):return ET.Element('edge',dict(id=i,**{'from':a,'to':b},shape=shape))
    roads={'1010694249':edge('1010694249','a','b','0,0 50,0 100,0'),
           'short':edge('short','b','c','100,0 120,0'),
           'exit':edge('exit','c','d','120,0 170,0 220,0')}
    assert region(roads,{'lights':{'a','e'}})=={'a','b','c','e'}


def test_outer_lane_coordinates_and_attributes_are_kept():
    e=ET.fromstring('<edge id="road" from="a" to="b" shape="0,0 50,0 100,0"><lane id="road_0" index="0" speed="10" width="3.2" shape="0,-2 50,-2 100,-2" length="100"/></edge>')
    split=dict(point=[50,0],incoming=True,shape_index=1,node='cut')
    r=preserve_outer(e,split);l=r.find('lane')
    assert points(l.get('shape'))==[(0,-2),(50,-2)]
    assert l.get('speed')=='10' and l.get('width')=='3.2'
    assert l.get('id')=='road_0' and r.get('to')=='cut'
    assert e.get('to')=='b' and e.find('lane').get('length')=='100'


def test_control_records_every_failed_gate_without_admitting_candidates():
    r=json.loads((HERE/'evidence/redraw_checks.json').read_text())
    assert r['admitted']==all(r['gates'].values())
    assert r['new_vehicle_runs']==0 if not r['admitted'] else True
    path=HERE/'evidence/redraw_free_times.csv.gz'
    with gzip.open(path,'rt') as f:rows=list(csv.DictReader(f))
    assert sum(x['passes']=='False' for x in rows)==r['free_time_failures']
    assert all((abs(float(x['relative_change']))<=.02)==(x['passes']=='True') for x in rows)
    with gzip.open(HERE/'evidence/redraw_yielding.csv.gz','rt') as f:diffs=list(csv.DictReader(f))
    assert len(diffs)==r['yielding_differences']
    assert all(x['before']!=x['after'] and x['reason'] for x in diffs)
    b=json.loads((HERE/'evidence/redraw_bytes.json').read_text())
    assert b['independently_verified']
    assert b['independent_source']['sha256']==b['independent_output']['sha256']
    with gzip.open(HERE/'evidence/redraw_area.json.gz','rt') as f:a=json.load(f)
    assert all(min(s['from_start_m'],s['to_end_m'])>=30 for s in a['splits'])
    assert len(a['selected'])<a['whole_map_roads']


def test_lane_end_gate_keeps_exact_point_one_tolerance():
    r=ET.Element('net')
    for name,shape in [('a','0,0 10,0'),('b','10.09,0 20,0')]:
        e=ET.SubElement(r,'edge',id=name)
        ET.SubElement(e,'lane',id=name+'_0',shape=shape)
    ET.SubElement(r,'connection',{'from':'a','to':'b','fromLane':'0','toLane':'0'})
    assert geometry_gaps(r)==[]
    r.findall('edge')[1].find('lane').set('shape','10.11,0 20,0')
    assert geometry_gaps(r)[0]['gap_m']==.11


def test_boundary_clearance_checks_trimmed_lane_ends_too():
    lane=ET.Element('lane',shape='25,0 50,0 75,0')
    assert split_index([(0,0),(50,0),(100,0)],[lane]) is None
