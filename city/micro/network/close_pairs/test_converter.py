"""Tiny real converter test; no city files or traffic comparison."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import BIN, HERE, blocks, digest, save
from publish import key, publish
from process import execute, simulate
from join_groups import join_many


@pytest.mark.skipif(not (BIN/'netconvert').exists(),reason='SUMO converter is not installed')
@pytest.mark.parametrize('automatic_cut',[False,True])
@pytest.mark.parametrize('chain',[False,True])
def test_small_join_and_cache(tmp_path,automatic_cut,chain):
    # Two harmless middle points exercise a complete accepted tool path.
    nodes=ET.Element('nodes')
    positions=[('left',-100),('a',0),('b',5)]+([('c',10)] if chain else [])+[('right',110)]
    streets=[('in','left','a'),('piece','a','b')]+([('piece_extra','b','c'),('out','c','right')] if chain else [('out','b','right')])
    for suffix,offset in [('',0),('2',1000)]:
        for name,x in positions:
            ET.SubElement(nodes,'node',id=name+suffix,x=str(x+offset),y='0',type='priority')
    edges=ET.Element('edges')
    for suffix in ('','2'):
        for name,u,v in streets:
            ET.SubElement(edges,'edge',id=name+suffix,**{'from':u+suffix,'to':v+suffix},priority='2',speed='10',numLanes='1')
            ET.SubElement(edges,'edge',id='-'+name+suffix,**{'from':v+suffix,'to':u+suffix},priority='2',speed='10',numLanes='1')
    nfile=tmp_path/'nodes.xml';efile=tmp_path/'edges.xml';source=tmp_path/'source.net.xml.gz'
    ET.ElementTree(nodes).write(nfile);ET.ElementTree(edges).write(efile)
    result=execute([BIN/'netconvert','--node-files',nfile,'--edge-files',efile,
                    '--output-file',source,'--no-turnarounds','true','--offset.disable-normalization','true'],tmp_path/'initial')
    assert result['returncode']==0
    groups=[dict(id='toy',nodes=['a','b']),dict(id='toy2',nodes=['a2','b2'])]
    if chain:
        groups[0]['nodes'].append('c');groups[1]['nodes'].append('c2')
    if not automatic_cut:
        for group in groups:group['source']=str(source)
    folder=tmp_path/'join'
    reports=join_many(source,groups,folder)
    if chain:
        assert all(r['status']=='REFUSED' and 'missing outside width' in r['reason'] for r in reports.values())
        assert not (folder/'drawing.net.xml.gz').exists()
        return
    assert reports['toy']['status']=='GATES_PASSED',reports
    assert reports['toy']['proof']['ways_through']==2
    assert reports['toy']['isolated_paths']==2
    assert reports['toy2']['status']=='GATES_PASSED',reports
    assert reports['toy2']['proof']['ways_through']==2
    assert join_many(source,groups,folder)==reports
    target=tmp_path/'review.net.xml.gz'
    proof=publish(source,target,reports)
    assert proof['groups']==['toy','toy2']
    actual={key(t,s):(t,s) for t,s in blocks(target)[1] if key(t,s)}
    assert ('junction','joined_toy') in actual and ('junction','joined_toy2') in actual
    assert ('edge','piece') not in actual and ('edge','piece2') not in actual
    empty=tmp_path/'empty.rou.xml';empty.write_text('<routes/>')
    loaded=simulate(target,empty,tmp_path/'published_load',42,0)
    assert loaded['returncode']==0 and not loaded['warnings']
    manifest=folder/'manifest.json'
    text=manifest.read_text();manifest.write_text(text.replace(digest(source),'changed'))
    with pytest.raises(ValueError,match='stale static'):
        join_many(source,groups,folder)
