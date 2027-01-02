"""Pure small-file checks; these run while another simulation is busy."""
import csv
import gzip
import json
import xml.etree.ElementTree as E
import pytest
from cut_area import intersects,segments,demand
from measure import fcd


def test_rectangle_includes_crossing_segments_and_excludes_outside():
    assert intersects([(-5,5),(15,5)],(0,0,10,10))
    assert intersects([(0,-1),(0,11)],(0,0,10,10))
    assert not intersects([(-5,-5),(-1,-1)],(0,0,10,10))
    assert not intersects([(2,20),(8,20)],(0,0,10,10))


def test_every_visit_survives_reentry():
    assert list(segments(['outside','a','b','outside','b','outside'],{'a','b'}))==[(1,3),(4,5)]


def test_demand_keeps_all_visits_and_partial_first_edge_time(tmp_path):
    net=tmp_path/'net.xml'
    net.write_text('<net><edge id="outside" from="x" to="y"><lane length="100" speed="10"/></edge>'
                   '<edge id="a" from="y" to="z"><lane length="20" speed="10"/></edge></net>')
    area=tmp_path/'area.xml'
    (tmp_path/'area.xml.area.json').write_text(json.dumps(dict(selected=['a'])))
    source=tmp_path/'source.xml'
    source.write_text('<routes><vehicle id="v" depart="7" departPos="50"><route edges="outside a outside a"/></vehicle></routes>')
    output=tmp_path/'out.xml';ledger=tmp_path/'out.json.gz'
    r=demand(source,net,area,output,ledger)
    assert r['distinct_cars']==1 and r['visits']==2 and r['dropped_visits']==0
    trips=E.parse(output).getroot()
    assert [t.get('id') for t in trips]==['v.visit0','v.visit1']
    assert [float(t.get('depart')) for t in trips]==[12,24]
    with pytest.raises(ValueError,match='cannot exceed'):
        demand(source,net,area,tmp_path/'no',tmp_path/'none',100,30)


def test_standstill_and_recovery_and_queue_zero(tmp_path):
    p=tmp_path/'fcd.xml.gz'
    with gzip.open(p,'wt') as f:
        f.write('<fcd-export>')
        for t in range(302):
            speed=0 if t<300 else 1
            f.write(f'<timestep time="{t}"><vehicle id="v" lane="road_0" speed="{speed}"/></timestep>')
        f.write('</fcd-export>')
    cars,queues,frames=fcd(p,{'here':['road'],'elsewhere':['absent']})
    assert cars['v']['stood300'] and cars['v']['moved_on_after300s']
    assert cars['v']['stand_edges']=={'road'}
    assert queues[0,'here']['sum']==60 and queues[0,'elsewhere']['sum']==0
    assert frames[5]==2


def test_short_stop_is_not_three_hundred(tmp_path):
    p=tmp_path/'fcd.xml.gz'
    with gzip.open(p,'wt') as f:
        f.write('<fcd-export>'+''.join(f'<timestep time="{t}"><vehicle id="v" lane="road_0" speed="0"/></timestep>' for t in range(299))+'</fcd-export>')
    cars,_,_=fcd(p,{})
    assert not cars['v']['stood300']


def test_origin_keeps_schedule_not_old_insertion_delay(tmp_path):
    net=tmp_path/'net.xml';net.write_text('<net><edge id="a" from="x" to="y"><lane length="100" speed="10"/></edge></net>')
    (tmp_path/'area.xml.area.json').write_text(json.dumps(dict(selected=['a'])))
    source=tmp_path/'source.xml';source.write_text('<routes><vehicle id="v" depart="7"><route edges="a"/></vehicle></routes>')
    obs=tmp_path/'obs.xml';obs.write_text('<routes><vehicle id="v" depart="50"><route edges="a" exitTimes="60"/></vehicle></routes>')
    result=demand(source,net,tmp_path/'area.xml',tmp_path/'trips.xml',tmp_path/'ledger.gz',observed=obs)
    assert E.parse(tmp_path/'trips.xml').getroot()[0].get('depart')=='7.0'
    assert result['counts']['source_origin_schedule']==1
