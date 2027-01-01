"""Regressions for evidence, geometry, demand retention and failed admission."""
import json
import math
import xml.etree.ElementTree as ET

import pytest

import audit
import checks
import flare
import visits
from common import HERE, blocks
from finalize import untouched
from study import measure


def small_network(gap=0):
    r=ET.Element('net')
    for name,shape in [('a','0,0 10,0'),(':j_0',f'{10+gap},0 12,0'),('b','12,0 22,0')]:
        attributes=dict(id=name)
        if name.startswith(':'):
            attributes['function']='internal'
        else:
            attributes.update({'from':'x' if name=='a' else 'j','to':'j' if name=='a' else 'y'})
        e=ET.SubElement(r,'edge',attributes)
        ET.SubElement(e,'lane',dict(id=name+'_0',index='0',shape=shape,length='10',speed='10'))
    ET.SubElement(r,'connection',{'from':'a','to':'b','fromLane':'0','toLane':'0','via':':j_0_0'})
    ET.SubElement(r,'connection',{'from':':j_0','to':'b','fromLane':'0','toLane':'0'})
    j=ET.SubElement(r,'junction',dict(id='j',incLanes='a_0',intLanes=':j_0_0'))
    ET.SubElement(j,'request',dict(index='0',foes='0',response='0'))
    return r


def test_sumo_references_are_not_a_geometry_proof():
    r=small_network(gap=4)
    assert checks.structure(r)==[]
    gaps=checks.geometry_gaps(r)
    assert len(gaps)==1 and gaps[0]['gap_m']==4
    assert checks.geometry_gaps(small_network())==[]


def test_bad_right_of_way_and_missing_lane_are_rejected():
    r=small_network()
    r.find('junction/request').set('foes','00')
    r.find('connection').set('fromLane','9')
    errors=checks.structure(r)
    assert any('missing lane a_9' in e for e in errors)
    assert any('right-of-way bit width' in e for e in errors)


def test_visits_keep_reentries_and_cut_fringe_transitions():
    route=['outside','a','b','c','outside','a','b']
    selected={'a','b','c'}
    result=list(visits.segments(route,selected,{('a','b')}))
    assert result==[(1,3),(3,4),(5,7)]
    retained=[e for a,b in result for e in route[a:b]]
    assert retained==[e for e in route if e in selected]


def test_undivided_tags_and_unknown_odd_split():
    assert audit.lane_tag({'lanes':'4'})==2
    assert audit.lane_tag({'lanes':'3'}) is None
    assert audit.lane_tag({'lanes':'4','oneway':'yes'})==4
    assert audit.lane_tag({'lanes':'5','lanes:forward':'3'},negative=True)==2
    assert audit.lane_tag({}) is None


def test_distance_does_not_confuse_longitudinal_gap_with_separation():
    line=[(0,0),(100,0)]
    assert audit.distance((50,9),line)==9
    assert audit.distance((110,0),line)==10
    assert audit.at(line,.5)==(50,0)


def test_flare_keeps_old_endpoints_and_total_edge_length():
    e=ET.Element('edge',{'id':flare.PREVIOUS,'from':'x','to':'y','shape':'0,0 0,136.15'})
    for k in range(4):
        ET.SubElement(e,'lane',dict(id=flare.PREVIOUS+'_'+str(k),index=str(k),length='136.15',speed='16.67',
                                   shape=f'{k*3.2:.2f},0 {k*3.2:.2f},136.15'))
    prefix,tail,node=flare.split_edge(e)
    assert math.isclose(float(prefix.find('lane').get('length'))+float(tail.find('lane').get('length')),136.15)
    assert math.isclose(float(tail.find('lane').get('length'))+7.26+5.06,60)
    for old,left,right in zip(e.findall('lane'),prefix.findall('lane'),tail.findall('lane')):
        assert tuple(map(float,old.get('shape').split()[0].split(',')))==tuple(map(float,left.get('shape').split()[0].split(',')))
        assert left.get('shape').split()[-1]==right.get('shape').split()[0]
        assert tuple(map(float,old.get('shape').split()[-1].split(',')))==tuple(map(float,right.get('shape').split()[-1].split(',')))
    assert flare.normalized((flare.PREVIOUS,flare.TAIL)) is None
    assert flare.normalized((flare.TAIL,'z'))==(flare.PREVIOUS,'z')


def test_delay_includes_unfinished_and_never_entered(tmp_path):
    p=tmp_path/'trips.xml'
    p.write_text('<tripinfos><tripinfo id="a" depart="2" arrival="9" departDelay="2" timeLoss="3"/>'
                 '<tripinfo id="b" depart="5" arrival="-1" departDelay="1" timeLoss="7"/>'
                 '<tripinfo id="c" depart="-1" arrival="-1"/></tripinfos>')
    result=measure(p,{'a':0,'b':4,'c':5390})
    assert result['delay_s']==22
    assert (result['scheduled'],result['entered'],result['finished'],result['unfinished'],result['never_entered'])==(3,2,1,1,1)
    with pytest.raises(AssertionError):
        measure(p,{'a':0,'b':4,'c':5390,'missing':0})


def test_untouched_byte_proof_detects_unrelated_edit(tmp_path):
    first=tmp_path/'a.xml';second=tmp_path/'b.xml'
    text='<net version="1">\n    <edge id="road" from="a" to="b">\n        <lane id="road_0" speed="10"/>\n    </edge>\n</net>\n'
    first.write_text(text);second.write_text(text.replace('speed="10"','speed="11"'))
    info={'target_edges':[],'affected_junctions':[]}
    assert untouched(first,info)!=untouched(second,info)
    assert ''.join(t for _,t in blocks(first))==text


@pytest.mark.parametrize('case',['two','flare'])
def test_round2_candidate_has_connected_geometry_and_same_yielding(case):
    report=json.loads((HERE/f'evidence/{case}_checks.json').read_text())
    assert report['admitted'] is False
    assert any('new non-yielding' in e for e in report['errors'])
    assert report['geometry_gaps']==report['baseline_geometry_gaps']==[]
    yielding=json.loads((HERE/f'evidence/{case}_yielding.json').read_text())
    assert yielding['ordered_pairs']>0 and yielding['differences']==[]
    assert report['movements_before']==report['movements_after']==91
    proof=json.loads((HERE/f'evidence/{case}_bytes.json').read_text())
    assert proof['unchanged_before']==proof['unchanged_after']


def test_archived_patch_replays_exact_text_and_refuses_wrong_input(tmp_path):
    import gzip
    from apply_text import apply
    from common import digest
    source=tmp_path/'source.xml'
    original='<net version="1">\n    <edge id="road" from="a" to="b"/>\n</net>\n'
    source.write_text(original)
    replacement='    <edge id="road" from="a" to="b" name="review"/>\n'
    path=tmp_path/'patch.json.gz'
    with gzip.open(path,'wt') as f:
        json.dump(dict(source_sha256=digest(source),replacements=[dict(kind='road',id='road',text=replacement)]),f)
    out=tmp_path/'out.xml'
    apply(source,path,out)
    assert out.read_text()==original.replace('    <edge id="road" from="a" to="b"/>\n',replacement)
    source.write_text(original+'\n')
    with pytest.raises(ValueError,match='checksum'):
        apply(source,path,out)


def test_failed_admission_blocks_replay_before_starting_sumo(monkeypatch,tmp_path):
    import study
    def unexpected(*args):
        pytest.fail('A blocked candidate must never start SUMO')
    (tmp_path/'evidence').mkdir()
    (tmp_path/'evidence/two_checks.json').write_text(json.dumps({'admitted':False}))
    monkeypatch.setattr(study,'HERE',tmp_path)
    monkeypatch.setattr(study,'morning',unexpected)
    with pytest.raises(RuntimeError,match='two candidate is blocked'):
        study.main()


def test_tag_map_count_mismatch_is_its_own_visible_contradiction():
    road=dict(id='1',name='test road',n=4,line=[(0,0),(100,0)],length=100,
              reverse=False,**{'from':'x','to':'y'})
    rows=audit.screen({'1':road},{'1':{'oneway':'yes','lanes':'3'}},{'x':['1'],'y':['1']})
    assert rows[0]['count_vs_tag']=='yes'
    assert rows[0]['group']=='the map contradicts itself'
    assert rows[0]['b_halves_do_not_fit']=='unknown'


def test_reference_line_is_not_used_as_carriageway_centre():
    lanes=[{'shape':'0,0 10,0'},{'shape':'0,3.2 10,3.2'}]
    assert audit.carriageway_line(lanes)==[(0.0,1.6),(10.0,1.6)]


def test_opposite_turn_tags_do_not_flag_this_direction():
    road=dict(id='1',name='test',n=2,line=[(0,0),(100,0)],length=100,
              reverse=True,**{'from':'x','to':'y'})
    row=audit.screen({'1':road},{'1':{'lanes':'4','turn:lanes:backward':'left|through|right'}},
                     {'x':['1'],'y':['1']})[0]
    assert row['d_tag_conflict']=='unknown'
    assert audit.turn_fields({'turn:lanes':'a|b'},False,False)=={}


def test_synthetic_default_is_not_verified_builder_provenance():
    road=dict(id='1000000000001',name='',n=1,line=[(0,0),(100,0)],length=100,
              reverse=False,**{'from':'x','to':'y'})
    row=audit.screen({road['id']:road},{},{'x':[road['id']],'y':[road['id']]})[0]
    assert 'provenance UNKNOWN' in row['count_source']


def test_missing_priority_table_and_negative_signal_index_are_rejected():
    r=small_network()
    j=r.find('junction');j.remove(j.find('request'))
    assert any('missing right-of-way' in e for e in checks.structure(r))
    t=ET.SubElement(r,'tlLogic',id='light');ET.SubElement(t,'phase',state='G')
    c=r.find('connection');c.set('tl','light');c.set('linkIndex','-1')
    assert any('invalid light index' in e for e in checks.structure(r))
    c.set('from','missing')
    assert any('missing lane missing_0' in e for e in checks.structure(r))
