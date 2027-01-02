"""Fast tests, without a city simulation or a memory gate."""
import xml.etree.ElementTree as E
import pytest
from make_one_way import prune, make
from move_ends import move_end, nearest, point_at, position


def sample():
    texts=[('edge','    <edge id="a" from="x" to="j"><lane id="a_0"/></edge>\n'),
           ('edge','    <edge id="b" from="j" to="x"><lane id="b_0"/></edge>\n'),
           ('edge','    <edge id=":j_0" function="internal"><lane id=":j_0_0"/></edge>\n'),
           ('edge','    <edge id=":j_1" function="internal"><lane id=":j_1_0"/></edge>\n'),
           ('junction','    <junction id="j" incLanes="a_0 b_0" intLanes=":j_0_0 :j_1_0">\n        <request index="0" response="10" foes="10" cont="0" />\n        <request index="1" response="01" foes="01" cont="0" />\n    </junction>\n'),
           ('tlLogic','    <tlLogic id="j" programID="0">\n        <phase duration="20" state="Gr" />\n    </tlLogic>\n'),
           ('connection','    <connection from="a" to="b" fromLane="0" toLane="0" via=":j_0_0" tl="j" linkIndex="0"/>\n'),
           ('connection','    <connection from="b" to="a" fromLane="0" toLane="0" via=":j_1_0" tl="j" linkIndex="1"/>\n'),
           ('connection','    <connection from=":j_0" to="b" fromLane="0" toLane="0"/>\n'),
           ('connection','    <connection from=":j_1" to="a" fromLane="0" toLane="0"/>\n')]
    return texts


def test_prune_keeps_conflict_submatrix_and_shared_light():
    # One independent retained movement; remove only the other movement.
    parts=sample()
    parts[7]=('connection',parts[7][1].replace('from="b" to="a"','from="b" to="b"'))
    parts[9]=('connection',parts[9][1].replace('to="a"','to="b"'))
    out,_=prune('',parts,{'a'})
    root=E.fromstring('<net>'+''.join(t for _,t in out)+'</net>')
    assert [e.get('id') for e in root.findall('edge')]==['b',':j_1']
    row=root.find('junction/request')
    assert row.attrib==dict(index='0',response='0',foes='0',cont='0')
    assert root.find('tlLogic/phase').get('state')=='r'
    assert root.find('connection').get('linkIndex')=='0'
    assert parts[1] in out


def test_no_silent_partial_internal_lane_deletion():
    p=sample()
    p[2]=('edge',p[2][1].replace('</edge>','<lane id=":j_0_1"/></edge>'))
    with pytest.raises(ValueError,match='partial internal'):
        prune('',p,{'a'})


def test_refuse_osm_before_writing(tmp_path):
    with pytest.raises(ValueError,match='new lane shapes'):
        make(tmp_path/'source',tmp_path/'out', 'osm')
    assert not (tmp_path/'out').exists()


def test_projection_uses_geometry_and_simulation_length():
    shape=[(0,0),(0,10),(10,10)]
    assert point_at(shape,10,40)==(0,5)
    assert nearest(shape,(4,12),40)==(2,28)
    roads={'-1321626623~8':dict(shape=[(10,3),(0,3)],length=10),
           '1527901559~1':dict(shape=[(0,0),(10,0)],length=20)}
    edge,pos,row=move_end('-1321626623~8','2','departPos',roads)
    assert edge=='1527901559~1' and float(pos)==16
    assert row['extra_metres']==3


def test_unresolved_positions_are_refused():
    with pytest.raises(ValueError,match='symbolic'):
        position('random',100,'departPos')
    with pytest.raises(ValueError,match='outside'):
        position('110',100,'arrivalPos')
    assert position('-5',100,'arrivalPos')==95


def test_second_part_of_waiting_path_is_removed():
    p=sample()
    p[2]=('edge',p[2][1])
    p.append(('edge','    <edge id=":j_2" function="internal"><lane id=":j_2_0"/></edge>\n'))
    p[4]=('junction',p[4][1].replace('intLanes=":j_0_0 :j_1_0"','intLanes=":j_2_0 :j_1_0"'))
    p[7]=('connection',p[7][1].replace('from="b" to="a"','from="b" to="b"'))
    p[9]=('connection',p[9][1].replace('to="a"','to="b"'))
    p[8]=('connection',p[8][1].replace('toLane="0"','toLane="0" via=":j_2_0"'))
    p.append(('connection','    <connection from=":j_2" to="b" fromLane="0" toLane="0"/>\n'))
    p.append(('junction','    <junction id=":j_2_0" type="internal" incLanes=":j_0_0" intLanes=":j_1_0"/>\n'))
    out,_=prune('',p,{'a'})
    result=''.join(t for _,t in out)
    assert ':j_2' not in result and ':j_0' not in result
    assert ':j_1_0' in result


def test_move_preserves_departure_and_unmoved_attributes(tmp_path):
    from move_ends import move
    net=tmp_path/'net.xml'
    net.write_text('<net><edge id="-1321626623" from="x" to="y"><lane id="a" length="10" shape="10,3 0,3"/></edge>'
                   '<edge id="1527901559" from="y" to="x"><lane id="b" length="20" shape="0,0 10,0"/></edge></net>')
    trips=tmp_path/'in.xml'
    trips.write_text('<routes><trip id="one" depart="0.999" from="-1321626623" to="other" departPos="2" arrivalPos="4" color="red"/>'
                     '<trip id="two" depart="5" from="other" to="other"/></routes>')
    result=move(trips,tmp_path/'report.csv',tmp_path/'out.xml',net)
    assert result==dict(trips=2,moved_ends=1)
    before=E.parse(trips).getroot();after=E.parse(tmp_path/'out.xml').getroot()
    assert [(v.get('id'),v.get('depart')) for v in before]==[(v.get('id'),v.get('depart')) for v in after]
    assert after[0].get('color')=='red' and after[0].get('arrivalPos')=='4'
    assert before[1].attrib==after[1].attrib


def test_reported_bridge_stub_end_uses_legal_street():
    roads={'-653884074#1':dict(shape=[(0,0),(10,0)],length=10),
           '653884074#0':dict(shape=[(10,3),(0,3)],length=10)}
    edge,pos,row=move_end('-653884074#1','5','departPos',roads)
    assert edge=='653884074#0' and float(pos)==5 and row['extra_metres']==3
