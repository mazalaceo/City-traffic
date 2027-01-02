"""Small regression tests; no city files are required."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import Network, attrs, blocks, classify, write_map
from join_groups import check_paths, graft
from move_trips import remap


def edge(e,u,v,length=10,speed=10,shape=None):
    shape=shape or '0,0 10,0'
    return ('edge',f'    <edge id="{e}" from="{u}" to="{v}" priority="2" type="highway.residential">\n'
            f'        <lane id="{e}_0" index="0" speed="{speed}" length="{length}" shape="{shape}"/>\n'
            '    </edge>\n')


def node(n,x,kind='priority'):
    return ('junction',f'    <junction id="{n}" type="{kind}" x="{x}" y="0" incLanes="" intLanes="" shape="0,0 1,0 1,1"/>\n')


def connection(a,b,state='M'):
    return ('connection',f'    <connection from="{a}" to="{b}" fromLane="0" toLane="0" state="{state}"/>\n')


def tiny():
    return [edge('in','left','a'),edge('piece','a','b',.2),edge('out','b','right'),
            node('left',-10),node('a',0),node('b',5),node('right',15),
            connection('in','piece'),connection('piece','out')]


def write(path,parts):
    write_map(path,'<?xml version="1.0"?>\n<net version="1.20">\n',parts+[('', '</net>\n')])


def test_composed_lane_paths_and_priority():
    before=Network(tiny())
    after=Network([edge('in','left','j'),edge('out','j','right'),node('j',2),connection('in','out')])
    assert check_paths(before,after,{'a','b'},'j')=={('in','out','0','0')}
    bad=Network([edge('in','left','j'),edge('out','j','right'),node('j',2),connection('in','out','m')])
    with pytest.raises(ValueError,match='priority'):check_paths(before,bad,{'a','b'},'j')


def test_added_and_lost_paths_refuse():
    before=Network(tiny())
    after=Network([edge('in','left','j'),edge('out','j','right'),node('j',2)])
    with pytest.raises(ValueError,match='lane (paths|turn)'):check_paths(before,after,{'a','b'},'j')


def test_light_is_list_only():
    parts=tiny()+[node('b',5,'traffic_light')]
    assert classify(Network(parts),{'a','b'})[0]=='b_light'


def test_geometry_independent_of_cars():
    assert classify(Network(tiny()),{'a','b'})[0]=='a_possible'
    parts=[x for x in tiny() if not (x[0]=='junction' and attrs(x[1])['id']=='b')]+[node('b',30)]
    assert classify(Network(parts),{'a','b'})[0]=='c_outline'


def drawing():
    return [edge('in','left','joined',10,shape='0,0 10,0'),
            edge('out','joined','right',10,shape='0,0 10,0'),
            node('joined',2),connection('in','out')]


def test_sparse_graft_leaves_other_text():
    parts=tiny()+[('','\n<!-- untouched -->\n')]
    out,proof=graft('',parts,drawing(),{'a','b'},'joined')
    assert ('','\n<!-- untouched -->\n') in out
    assert proof['ways_through']==1 and proof['byte_gate']


@pytest.mark.parametrize('what',['speed','far','length','lengthen','interior'])
def test_road_mutations_refuse(what):
    d=drawing()
    if what=='speed':d[0]=edge('in','left','joined',10,speed=20)
    if what=='far':d[0]=edge('in','left','joined',10,shape='-5,0 10,0')
    if what=='length':d[0]=edge('in','left','joined',1)
    if what=='lengthen':d[0]=edge('in','left','joined',20)
    if what=='interior':d[0]=edge('in','left','joined',10,shape='0,0 5,1 10,0')
    with pytest.raises(ValueError):graft('',tiny(),d,{'a','b'},'joined')


def maps(tmp_path):
    old,new=tmp_path/'old.xml',tmp_path/'new.xml'
    write(old,tiny());write(new,drawing())
    return old,new


def test_route_and_end_translation_keeps_ids_departures(tmp_path):
    old,new=maps(tmp_path)
    source=tmp_path/'routes.xml'
    source.write_text('<routes><vehicle id="one" depart="7" departPos="0.1"><route edges="piece out"/></vehicle>'
                      '<vehicle id="two" depart="8"><route edges="in piece out"/></vehicle></routes>')
    target=tmp_path/'after.xml';ledger=tmp_path/'ends.json'
    result=remap(source,target,old,new,ledger)
    cars=ET.parse(target).getroot().findall('vehicle')
    assert [(v.get('id'),v.get('depart')) for v in cars]==[('one','7'),('two','8')]
    assert [v.find('route').get('edges') for v in cars]==['out','in out']
    assert result['changed_routes']==2
    assert result['lost']==0 and result['moved_ends'][0]['old_edge']=='piece'
    assert result['moved_ends'][0]['distance_m']>=0


def test_entirely_vanished_trip_is_not_lost(tmp_path):
    old,new=maps(tmp_path)
    source=tmp_path/'trips.xml';source.write_text('<routes><trip id="one" depart="1" from="piece" to="piece"/></routes>')
    target=tmp_path/'after.xml'
    report=remap(source,target,old,new,tmp_path/'ledger.json')
    car=ET.parse(target).getroot().find('trip')
    assert car.get('from')==car.get('to')=='out'
    assert report['vehicles']==1 and len(report['moved_ends'])==2


def test_unknown_symbolic_endpoint_refuses(tmp_path):
    old,new=maps(tmp_path)
    source=tmp_path/'routes.xml';source.write_text('<routes><vehicle id="one" depart="0" departPos="random"><route edges="piece out"/></vehicle></routes>')
    target=tmp_path/'after.xml'
    with pytest.raises(ValueError,match='symbolic'):remap(source,target,old,new,tmp_path/'ends.json')
    assert not target.exists()


def test_duplicate_ids_refuse(tmp_path):
    old,new=maps(tmp_path)
    source=tmp_path/'routes.xml';source.write_text('<routes><trip id="x" depart="0" from="in" to="out"/><trip id="x" depart="1" from="in" to="out"/></routes>')
    with pytest.raises(ValueError,match='duplicate'):remap(source,tmp_path/'out.xml',old,new,tmp_path/'ends.json')


def test_unfinished_delay_accounting_is_separate():
    from evaluate import summarize
    result=dict(returncode=0,warnings={},records=[
        dict(id='a',depart='1',arrival='10',departDelay='1',timeLoss='2'),
        dict(id='b',depart='3',arrival='-1',departDelay='2',timeLoss='4'),
        dict(id='c',depart='-1',arrival='-1',departDelay='-1',timeLoss='-1')],collisions=[])
    summary,rows=summarize(result,{'a':0,'b':1,'c':5},20)
    assert summary['unfinished']==2 and summary['lockup_screen']
    assert sum(summary['waiting_to_enter_s'].values())==18
    assert sum(summary['delay_on_road_s'].values())==6
    assert dict((r[0],r[2]) for r in rows)['c']==15


def test_missing_car_record_refuses():
    from evaluate import summarize
    with pytest.raises(ValueError,match='missing'):
        summarize(dict(records=[],collisions=[]),{'a':0},10)


def test_publish_checks_source_and_untouched_text(tmp_path,monkeypatch):
    import publish as module
    from model import digest,save
    oldparts=tiny()+[('','\n<!-- retain -->\n')]
    full=tmp_path/'full.xml';write(full,oldparts)
    case=tmp_path/'.work'/'g';case.mkdir(parents=True)
    before=case/'before.net.xml.gz';write(before,oldparts)
    after=case/'after.net.xml.gz';out,proof=graft('',oldparts,drawing(),{'a','b'},'joined')
    write(after,out)
    save(str(before)+'.area.json',{'source_sha256':digest(full)})
    gates={'g':dict(status='GATES_PASSED',candidate=str(after.relative_to(tmp_path)),
                    source_sha256=digest(before),target_sha256=digest(after))}
    monkeypatch.setattr(module,'HERE',tmp_path)
    target=tmp_path/'result.xml'
    report=module.publish(full,target,gates)
    assert '<!-- retain -->' in target.read_text()
    assert report['groups']==['g']
    before.write_bytes(b'damaged')
    with pytest.raises(ValueError,match='changed'):module.publish(full,tmp_path/'bad.xml',gates)


def test_removed_piece_permission_cannot_be_widened():
    parts=tiny()
    tag,text=parts[1]
    parts[1]=(tag,text.replace('index="0"','index="0" disallow="bus"'))
    with pytest.raises(ValueError,match='vehicle-class ways'):
        graft('',parts,drawing(),{'a','b'},'joined')


def priority_fixture(name,flipped=False):
    parts=[edge('in','left',name),edge('out',name,'right'),
           edge('other_in','up',name),edge('other_out',name,'down')]
    lanes=' '.join(':'+name+'_'+str(i)+'_0' for i in (0,1))
    p,q=('10','00') if flipped else ('00','01')
    parts.append(('junction',f'    <junction id="{name}" type="priority" x="0" y="0" intLanes="{lanes}">\n'
                  f'        <request index="0" response="{p}" foes="10" cont="0"/>\n'
                  f'        <request index="1" response="{q}" foes="01" cont="0"/>\n'
                  '    </junction>\n'))
    for i,(a,b) in enumerate([('in','out'),('other_in','other_out')]):
        via=':'+name+'_'+str(i)+'_0';internal=via.rsplit('_',1)[0]
        parts.append(('edge',f'    <edge id="{internal}" function="internal">\n'
                      f'        <lane id="{via}" index="0" speed="10" length="10" shape="0,0 10,0"/>\n'
                      '    </edge>\n'))
        parts.append(('connection',f'    <connection from="{a}" to="{b}" fromLane="0" toLane="0" via="{via}" state="m"/>\n'))
        parts.append(connection(internal,b))
    return parts


def test_relative_priority_survives_partly_minor_paths():
    from priority import check_priority
    old=priority_fixture('old');same=priority_fixture('joined');flipped=priority_fixture('joined',True)
    # Both source movements have the same minor state letter in every case.
    assert check_paths(Network(old),Network(flipped),{'old'},'joined')
    assert check_priority(old,same,{'old'},'joined')==1
    with pytest.raises(ValueError,match='priority relation'):
        check_priority(old,flipped,{'old'},'joined')


def test_stop_control_is_not_replaced_by_an_uncontrolled_join(tmp_path):
    from join_groups import join_many
    parts=[(tag,text.replace('type="priority"','type="allway_stop"'))
           if tag=='junction' and attrs(text)['id']=='a' else (tag,text) for tag,text in tiny()]
    source=tmp_path/'stop.net.xml';write(source,parts)
    folder=tmp_path/'join'
    result=join_many(source,[dict(id='stop',nodes=['a','b'],source=str(source))],folder)
    assert result['stop']['status']=='REFUSED'
    assert 'unsupported priority control' in result['stop']['reason']
    assert not (folder/'drawing.net.xml.gz').exists()


@pytest.mark.parametrize('record',['<flow id="f" begin="0" end="10" number="1" from="piece" to="out"/>',
                                    '<route id="r" edges="piece out"/>'])
def test_unhandled_demand_cannot_silently_count_as_zero(tmp_path,record):
    old,new=maps(tmp_path)
    source=tmp_path/'source.xml';source.write_text('<routes>'+record+'</routes>')
    target=tmp_path/'after.xml'
    with pytest.raises(ValueError,match='explicit vehicles'):
        remap(source,target,old,new,tmp_path/'ends.json')
    assert not target.exists()


def test_numeric_endpoint_max_and_invalid_values():
    from move_trips import numeric
    lane={'length':'20'}
    assert numeric('max',lane,True)==20
    assert numeric('base',lane,True)==5.1
    assert numeric('-1',lane,False)==19
    for value in ('nan','inf','-inf','21','-21'):
        with pytest.raises(ValueError):numeric(value,lane,True)


def test_duplicate_group_names_refuse_before_files(tmp_path):
    from join_groups import join_many
    groups=[dict(id='same',nodes=['a','b']),dict(id='same',nodes=['c','d'])]
    with pytest.raises(ValueError,match='duplicate group ID'):
        join_many(tmp_path/'missing.xml',groups,tmp_path/'outputs')
    assert not (tmp_path/'outputs').exists()


def test_three_node_graft_preserves_the_composed_path():
    parts=[edge('in','left','a'),edge('p','a','b',.2),edge('q','b','c',.2),
           edge('out','c','right'),node('a',0),node('b',1),node('c',2),
           connection('in','p'),connection('p','q'),connection('q','out')]
    result,proof=graft('',parts,drawing(),{'a','b','c'},'joined')
    assert proof['ways_through']==1
    assert proof['removed_streets']==['p','q']
    assert Network(result).paths({'joined'})=={('in','out','0','0',True)}
