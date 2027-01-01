"""Small correctness checks; no city simulation is a unit test."""

from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest

from common import Network, blocks, lifts, write_xml
from drawing import gate_problems, materialize, room_shapes, sparse_patch, trimmed_road
from trials import visits


def network(path, separation=20, width='3.2'):
    root=ET.Element('net',version='1.20')
    coords={'A':(0,0),'B':(0,separation),'WA':(-20,0),'EA':(20,0),
            'WB':(-20,separation),'EB':(20,separation)}
    for name,(a,b) in {'ab':('A','B'),'ba':('B','A'),'wa':('WA','A'),
                        'ea':('A','EA'),'wb':('WB','B'),'eb':('B','EB')}.items():
        edge=ET.SubElement(root,'edge',id=name,**{'from':a,'to':b},priority='1')
        points=f'{coords[a][0]},{coords[a][1]} {coords[b][0]},{coords[b][1]}'
        ET.SubElement(edge,'lane',id=name+'_0',index='0',speed='10',length='20',width=width,shape=points)
    for name,(x,y) in coords.items():
        ET.SubElement(root,'junction',id=name,type='priority',x=str(x),y=str(y),incLanes='',intLanes='')
    write_xml(path,root)
    return Network(path)


@pytest.mark.parametrize('indent',[2,4])
def test_blocks_preserve_every_byte(tmp_path,indent):
    path=tmp_path/'net.xml'
    root=ET.Element('net',version='1.20')
    edge=ET.SubElement(root,'edge',id='a',**{'from':'A','to':'B'})
    ET.SubElement(edge,'lane',id='a_0')
    ET.SubElement(root,'junction',id='A')
    ET.indent(root,space=' '*indent)
    path.write_text('<?xml version="1.0"?>\n'+ET.tostring(root,encoding='unicode')+'\n')
    chunks=list(blocks(path))
    assert ''.join(text for _,text in chunks)==path.read_text()
    assert [tag for tag,_ in chunks if tag not in ('','header')]==['edge','junction']


def test_lifts_count_wait_and_collision(tmp_path):
    log=tmp_path/'log'
    log.write_text("Warning: Teleporting vehicle 'v1'; waited too long (yield), lane='e_0', time=300.00.\n"
                   "Warning: Teleporting vehicle 'v2'; junction collision with vehicle 'v3', lane=':n_0_0', time=301.00.\n")
    result=lifts(log)
    assert len(result)==2
    assert result[1]['reason']=='junction collision'
    assert result[1]['time']==301


def test_unknown_lift_format_is_not_ignored(tmp_path):
    log=tmp_path/'log'
    log.write_text("Teleporting vehicle 'x'; unknown format\n")
    with pytest.raises(ValueError,match='Unknown lift'):
        lifts(log)


def test_room_uses_widths_and_rejects_real_short_gap(tmp_path):
    wide=network(tmp_path/'wide.xml',separation=20,width='4')
    _,facts,gaps=room_shapes(wide,{'A','B'})
    assert all(g['free_centreline_m']==pytest.approx(16) for g in gaps)
    assert all(g['fits_car'] for g in gaps)
    assert all(f['crossing_width_m']==4 for f in facts)
    close=network(tmp_path/'close.xml',separation=9,width='4')
    _,_,gaps=room_shapes(close,{'A','B'})
    assert all(g['free_centreline_m']==pytest.approx(5) for g in gaps)
    assert not any(g['fits_car'] for g in gaps)


def test_no_combined_gate_can_preserve_opposite_states():
    light=ET.fromstring('<tlLogic><phase state="Gr"/><phase state="rG"/></tlLogic>')
    net=SimpleNamespace(lights={'t':light})
    record=dict(edges=['in','short','out'],key=['in','0','out','0'],
                gates=[dict(tl='t',index=0),dict(tl='t',index=1)])
    result=gate_problems(net,[record])
    assert len(result)==1
    assert result[0]['phase_states']==[['G','r'],['r','G']]
    assert not result[0]['any_simultaneous_green']
    record['gates']=[dict(tl='t',index=0),dict(tl='t',index=0)]
    assert gate_problems(net,[record])==[]


def test_repeated_visits_and_single_edge_visits_survive():
    path=['outside','a','b','outside','a','outside','b','c']
    assert list(visits(path,{'a','b','c'},{('a','b'),('b','c')}))==[(1,3),(4,5),(6,8)]
    assert list(visits(['a','c'],{'a','c'},set()))==[(0,1),(1,2)]


def test_connector_geometry_is_not_extended_twice():
    old=ET.fromstring('<edge id="e" from="A" to="B"><lane id="e_0" index="0" speed="10" length="0.2" shape="0,5 0,5.2"/></edge>')
    drawn=ET.fromstring('<edge id="e" from="A" to="B"><lane id="e_0" index="0" speed="10" length="8" shape="0,1 0,9"/></edge>')
    result=trimmed_road(old,drawn,True,True)
    assert result.find('lane').get('length')=='8'
    assert result.find('lane').get('shape')=='0,1 0,9'
    drawn.find('lane').set('speed','11')
    with pytest.raises(ValueError,match='Lane attributes'):
        trimmed_road(old,drawn,True,True)


def test_sparse_patch_preserves_every_outside_byte(tmp_path):
    before=network(tmp_path/'before.xml')
    candidate=network(tmp_path/'candidate.xml')
    candidate.nodes['A'].set('shape','0,0 1,0 1,1')
    # Persist the edited candidate exactly as a real local drawing would be.
    root=ET.parse(candidate.path).getroot()
    root.find("junction[@id='A']").set('shape','0,0 1,0 1,1')
    write_xml(candidate.path,root)
    candidate=Network(candidate.path)
    patches,additions=sparse_patch(before,candidate,{'A','B'},None)
    assert ('junction','WA') not in patches
    proof=materialize(before.path,tmp_path/'patched.xml.gz',patches,additions)
    assert proof['outside_bytes_identical']
    patched=Network(tmp_path/'patched.xml.gz')
    assert patched.nodes['A'].get('shape')=='0,0 1,0 1,1'
    assert ET.tostring(patched.nodes['WA'])==ET.tostring(before.nodes['WA'])


def test_schedule_keeps_departures_endpoints_and_reentries(tmp_path):
    from trials import schedule
    net=network(tmp_path/'net.xml')
    # Only these consecutive edges are connected inside the fixture.
    net.connections=[ET.Element('connection',**{'from':'ab','to':'ba'})]
    root=ET.Element('routes')
    car=ET.SubElement(root,'vehicle',id='v',depart='27',departPos='2',departLane='0',arrivalPos='3')
    ET.SubElement(car,'route',edges='outside ab ba outside ab')
    source=tmp_path/'source.xml';target=tmp_path/'local.xml'
    write_xml(source,root)
    counts=schedule(source,net,target)
    cars=ET.parse(target).getroot().findall('vehicle')
    assert counts==dict(source_cars=1,local_visits=2,one_edge_visits=1,unique_local_cars=1)
    assert [c.get('depart') for c in cars]==['27','27']
    assert [c.find('route').get('edges') for c in cars]==['ab ba','ab']
    assert all(c.get('departPos') is None for c in cars)
    assert cars[0].get('arrivalPos') is None
    assert cars[1].get('arrivalPos')=='3'


def test_unfinished_and_uninserted_cars_bound_delay(tmp_path,monkeypatch):
    from trials import measurements
    import sys
    net=network(tmp_path/'net.xml')
    routes=ET.Element('routes')
    for name,depart in [('entered','0'),('outside','100')]:
        car=ET.SubElement(routes,'vehicle',id=name,depart=depart)
        ET.SubElement(car,'route',edges='ab')
    routefile=tmp_path/'routes.xml';write_xml(routefile,routes)
    import gzip
    with gzip.open(tmp_path/'fcd.xml.gz','wt') as stream:
        stream.write('<fcd-export>')
        for t in range(300):
            stream.write(f'<timestep time="{t}"><vehicle id="entered" lane="ab_0" speed="0"/></timestep>')
        stream.write('</fcd-export>')
    (tmp_path/'tripinfo.xml').write_text('<tripinfos><tripinfo id="entered" depart="0" arrival="-1"/>'
                                       '<tripinfo id="outside" depart="-1" arrival="-1"/></tripinfos>')
    (tmp_path/'sumo.log').write_text('')
    # Only isolate the reporting arithmetic. Real overlap rules run in the study.
    module=SimpleNamespace(check_overlaps=lambda *a:dict(status='PASS',data={'overlaps':0},lines=[]))
    monkeypatch.setitem(sys.modules,'overlaps',module)
    result=measurements(tmp_path,net,routefile,300)
    assert result['standing_300s']==1
    assert result['not_finished']==2
    assert result['not_inserted']==1
    assert result['delay_lower_s']==496
    assert result['delay_upper_s'] is None
    assert result['delay_upper_unbounded']


def test_restore_refuses_a_different_source(tmp_path):
    import json
    from restore import restore
    source=tmp_path/'source.xml';source.write_text('different')
    patch=tmp_path/'patch.json'
    patch.write_text(json.dumps(dict(source_map_sha256='wrong',replacements=[],additions=[])))
    with pytest.raises(ValueError,match='fingerprint'):
        restore(source,patch,tmp_path/'out.xml.gz')
    assert not (tmp_path/'out.xml.gz').exists()


def test_far_road_endpoint_and_permissions_are_protected():
    from drawing import preserved_road
    old=ET.fromstring('<edge id="e" from="OUT" to="A" priority="3"><lane id="e_0" index="0" speed="10" disallow="bus" length="20" shape="0,0 0,20"/></edge>')
    new=ET.fromstring('<edge id="e" from="OUT" to="JOINED" priority="3"><lane id="e_0" index="0" speed="10" disallow="bus" length="15" shape="0,0 0,15"/></edge>')
    assert preserved_road(old,new,False,True)
    new.find('lane').set('shape','0,1 0,15')
    with pytest.raises(ValueError,match='Outer start'):
        preserved_road(old,new,False,True)
    new.find('lane').set('shape','0,0 0,15')
    new.find('lane').set('disallow','')
    with pytest.raises(ValueError,match='Forbidden lane'):
        preserved_road(old,new,False,True)


def test_reproduction_needs_the_same_source_morning_and_seed():
    from trials import reproduction_gate
    row=dict(morning=16,seed=42016,source_local_lifts=0,local_standing_300s=1,
             local_stop_examples=[dict(lane='failure_0')])
    sources={'N_s42/day_016/sambuu':[],
             'N_s42/chance1000_16/sambuu':[dict(lane='failure_0')]}
    result=reproduction_gate('sambuu',[row],sources,{16:42016})
    assert result['pooled_source_lane_matching_runs']==1
    assert not result['reproduced']
    row.update(seed=43016,source_local_lifts=1)
    assert reproduction_gate('sambuu',[row],sources,{16:42016})['reproduced']


def test_unchanged_xml_keeps_original_line_endings(tmp_path):
    import gzip
    source=tmp_path/'source.xml'
    original=b'<?xml version="1.0"?>\r\n<net version="1.20">\r\n  <junction id="A" />\r\n</net>\r\n'
    source.write_bytes(original)
    assert ''.join(text for _,text in blocks(source)).encode()==original
    target=tmp_path/'out.xml.gz'
    assert materialize(source,target,{},[])['outside_bytes_identical']
    with gzip.open(target,'rb') as stream:
        assert stream.read()==original


@pytest.mark.parametrize('case',['later_local','gap','duplicate'])
def test_stop_history_and_trip_integrity(tmp_path,monkeypatch,case):
    import gzip
    import sys
    import trials
    net=network(tmp_path/'net.xml')
    monkeypatch.setattr(trials,'SITES',{'test':{'B'}})
    monkeypatch.setitem(sys.modules,'overlaps',SimpleNamespace(
        check_overlaps=lambda *a:dict(status='PASS',data={},lines=[])))
    routes=ET.fromstring('<routes><vehicle id="v" depart="0"><route edges="ab"/></vehicle></routes>')
    routefile=tmp_path/'routes.xml';write_xml(routefile,routes)
    if case=='later_local':
        samples=[(t,'eb_0',0) for t in range(300)]+[(300,'ab_0',1)]+[(t,'ab_0',0) for t in range(301,601)]
    else:
        samples=[(t,'ab_0',0) for t in range(301) if t!=150]
    with gzip.open(tmp_path/'fcd.xml.gz','wt') as stream:
        stream.write('<fcd-export>')
        for t,lane,speed in samples:
            stream.write(f'<timestep time="{t}"><vehicle id="v" lane="{lane}" speed="{speed}"/></timestep>')
        stream.write('</fcd-export>')
    trip='<tripinfo id="v" depart="0" arrival="-1"/>'
    (tmp_path/'tripinfo.xml').write_text('<tripinfos>'+trip*(2 if case=='duplicate' else 1)+'</tripinfos>')
    (tmp_path/'sumo.log').write_text('')
    if case=='duplicate':
        with pytest.raises(ValueError,match='duplicate'):
            trials.measurements(tmp_path,net,routefile,601)
    else:
        result=trials.measurements(tmp_path,net,routefile,601)
        assert result['standing_300s']==(1 if case=='later_local' else 0)
        assert result['local_standing_300s']==(1 if case=='later_local' else 0)


def test_resume_refuses_changed_inputs(tmp_path):
    from common import checksum
    from trials import checked_resume
    net=tmp_path/'net';net.write_text('map')
    routes=tmp_path/'routes';routes.write_text('routes')
    manifest=dict(command=['sumo'],net_sha256=checksum(net),route_sha256=checksum(routes))
    record=dict(demand={'local_visits':2},insertion_wait_300s=0)
    assert checked_resume(record,manifest,['sumo'],net,routes,record['demand'])==(record,manifest)
    with pytest.raises(ValueError,match='differ'):
        checked_resume(record,manifest,['other'],net,routes,record['demand'])
    routes.write_text('changed')
    with pytest.raises(ValueError,match='differ'):
        checked_resume(record,manifest,['sumo'],net,routes,record['demand'])
