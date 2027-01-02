"""Structural review of the supplied wide map; pytest performs no simulation."""
import xml.etree.ElementTree as ET
from common import WORK,attrs,blocks,save
from widen_ring import RING,STUB


def read(path):
    h,p=blocks(path)
    edges={attrs(t)['id']:ET.fromstring(t) for g,t in p if g=='edge' and 'from' in attrs(t)}
    conn=[attrs(t) for g,t in p if g=='connection' and not attrs(t)['from'].startswith(':')]
    nodes={attrs(t)['id']:ET.fromstring(t) for g,t in p if g=='junction'}
    return edges,conn,nodes


def review():
    a,ac,aj=read(WORK/'after.net.xml.gz');b,bc,bj=read(WORK/'chief/wide.net.xml.gz')
    lost={(c['from'],c['to']) for c in ac}-{(c['from'],c['to']) for c in bc}
    added={(c['from'],c['to']) for c in bc}-{(c['from'],c['to']) for c in ac}
    assert all(STUB in pair for pair in lost) and not added
    assert a.keys()-b.keys()=={STUB}
    for eid,e in b.items():
        if RING.match(eid):assert len(e.findall('lane'))==2
    faults=[]
    for j,node in bj.items():
        rows=node.findall('request')
        for i,r in enumerate(rows):
            assert len(r.get('foes'))==len(rows)==len(r.get('response'))
            for k in range(i):
                if r.get('foes')[::-1][k]!=rows[k].get('foes')[::-1][i]:
                    assert ET.tostring(node)==ET.tostring(aj[j])
                    faults.append([j,i,k])
    changes={}
    for eid in ('1000000016535#0','1000000016535#1'):
        changes[eid]=[float(x[eid].find('lane').get('length')) for x in (a,b)]
    import json
    ends=json.loads((WORK/'chief/wide.net.xml.gz.proof.json').read_text())['crossings']
    conflict_pairs=0
    for node in ends:
        rows=bj[node].findall('request');mov={}
        for c in bc:
            if b[c['from']].get('to')==node:
                q=c['via'].rsplit('_',2);mov[int(q[-2])+int(q[-1])]=c['from']
        assert set(mov)==set(range(len(rows)))
        for i,r in enumerate(rows):
            for k in range(i):
                if r.get('foes')[::-1][k]=='1' and mov[i]!=mov[k]:
                    assert int(r.get('response')[::-1][k])+int(rows[k].get('response')[::-1][i])==1
                    conflict_pairs+=1
    # Only the stub removal may edit signal programmes.
    from make_one_way import prune
    from common import blocks
    h,p=blocks(WORK/'after.net.xml.gz');expected,_=prune(h,p,{STUB})
    expected_lights={attrs(t)['id']:t for g,t in expected if g=='tlLogic'}
    _,wp=blocks(WORK/'chief/wide.net.xml.gz')
    assert expected_lights=={attrs(t)['id']:t for g,t in wp if g=='tlLogic'}
    return dict(distinct_approach_conflict_pairs=conflict_pairs,light_programmes_match_stub_prune=True,status='VERIFIED structural SOFTWARE TEST; not collision admission',
                existing_asymmetric_foes=faults,lost=sorted(lost),added=sorted(added),side_lengths=changes)


def test_wide_structure():
    import pytest
    if not (WORK/'chief/wide.net.xml.gz').exists():pytest.skip('needs the large generated maps in work/one_way (not published)')
    assert review()['added']==[]


if __name__=='__main__':
    result=review();save(WORK/'wide_review.json',result);print(result)
