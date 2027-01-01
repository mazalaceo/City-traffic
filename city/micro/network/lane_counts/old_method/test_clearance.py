"""Round-4 geometric rejection; no vehicle test is allowed through a failed gate."""
import csv
import gzip
import json
import math
import xml.etree.ElementTree as ET
from common import HERE
from clearance import measure,clearance,CAR,HALF
from shapely.geometry import LineString


def path(curve,wait,index,j):
    incoming=[(-10,curve[0][1]),curve[0]]
    return dict(line=LineString(curve),full=LineString(incoming+curve[1:]),offset=LineString(incoming).length,
                wait=wait,index=index,junction=j,connection=ET.Element('connection'),plans={})


def test_crossing_normal_car_and_meeting_distance():
    j=ET.Element('junction');ET.SubElement(j,'request',response='10');ET.SubElement(j,'request',response='00')
    a=path([(0,0),(10,0)],3,0,j);b=path([(5,-5),(5,5)],0,1,j)
    r=measure(a,b)
    assert r['waits'] and not r['other_waits']
    assert math.isclose(r['stand_off_m'],2) and math.isclose(r['angle_deg'],90)
    assert not r['protrudes']
    a['wait']=5
    assert measure(a,b)['protrudes']


def test_rear_of_waiting_car_can_block_path_already_passed():
    j=ET.Element('junction');ET.SubElement(j,'request',response='10');ET.SubElement(j,'request',response='00')
    a=path([(0,0),(10,0)],7,0,j);b=path([(5,-5),(5,5)],0,1,j)
    assert measure(a,b)['stand_off_m']==-2
    assert clearance(a,b,7)<0
    assert CAR==5 and HALF==.9


def test_pre_run_tables_cover_all_pairs_and_both_drawings_blocked():
    for case,count,worse in [('two',280,79),('flare',278,70)]:
        with gzip.open(HERE/f'evidence/round4_{case}_pairs.csv.gz','rt') as f:rows=list(csv.DictReader(f))
        assert len(rows)==count
        assert sum(r['worse']=='True' for r in rows)==worse
        assert all('old_other_waits' in r and 'new_simultaneous_green' in r for r in rows)
        r=json.loads((HERE/f'evidence/round4_{case}_geometry.json').read_text())
        assert not r['admitted'] and r['blocked']
        assert any(b['latest_allowed_wait']<-.1 for b in r['blocked'])


def test_no_priority_or_speed_change_in_partial_draft():
    data=json.loads((HERE/'evidence/round4_invariants.json').read_text())
    for case in ('two','flare'):
        assert all(data['checks'][case].values())
