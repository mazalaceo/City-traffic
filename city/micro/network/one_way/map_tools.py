"""Build full wide and proposed street maps without a demand comparison."""
import json,math,re,xml.etree.ElementTree as E
from common import WORK,HERE,BIN,attrs,blocks,write_map,save,replace,digest,run
from split_road import split
from move_ends import points,nearest,point_at
from variant import build


def key(tag,t):
    a=attrs(t)
    if tag=='connection':return(tag,a['from'],a['to'],a['fromLane'],a['toLane'])
    return(tag,a['id'],a.get('programID')) if a.get('id') is not None else (tag,t)


def graft_difference(base,changed,full,target):
    _,b=blocks(base);_,c=blocks(changed);h,f=blocks(full)
    bm={key(g,t):(g,t) for g,t in b if g};cm={key(g,t):(g,t) for g,t in c if g}
    if len(bm)!=sum(bool(g) for g,t in b) or len(cm)!=sum(bool(g) for g,t in c):raise ValueError('duplicate cut-map key')
    changes={k:v for k,v in cm.items() if bm.get(k)!=v};gone=bm.keys()-cm.keys()
    if any(k[0] not in ('edge','junction','connection','tlLogic') for k in changes.keys()|gone):
        raise ValueError('graft cannot alter location, types or other map metadata')
    additions={k:v for k,v in changes.items() if k not in bm}
    full_keys=[key(g,t) for g,t in f if g]
    if len(full_keys)!=len(set(full_keys)):raise ValueError('duplicate full-map key')
    required=gone | (changes.keys() & bm.keys())
    if not required<=set(full_keys):raise ValueError('full map misses requested graft keys')
    if additions.keys() & set(full_keys):raise ValueError('new graft key already exists in full map')
    if any(k[0] not in {g for g,t in f} for k in additions):
        raise ValueError('new graft block type is absent from full map')
    done=set();out=[];count=0
    for g,t in f:
        k=key(g,t)
        if g not in done:
            out.extend(v for nk,v in additions.items() if v[0]==g);done.add(g)
        if k in gone or k in changes:
            assert bm[k]==(g,t),'source/cut disagreement '+str(k)
            if k in changes:out.append(changes[k])
        else:out.append((g,t));count+=1
    write_map(target,h,out)
    proof=dict(status='VERIFIED exact text graft SOFTWARE TEST',unchanged_elements=count,changed=len(changes),removed=len(gone),source=digest(full),result=digest(target))
    save(str(target)+'.proof.json',proof);return proof


def proposal():
    """Draw one new street between two existing streets. Its place is private: WORK/place.json holds west_road, west, bend, east_road, east."""
    place=json.loads((WORK/'place.json').read_text());west,bend,east_near=place['west'],place['bend'],place['east'];wr,er=place['west_road'],place['east_road']
    w=WORK/'proposal';w.mkdir(exist_ok=True)
    if any((w/name).exists() for name in ['west.net.xml.gz','split.net.xml.gz','B_drawn.net.xml.gz','B.net.xml.gz']):
        raise ValueError('existing proposal outputs are not a validated cache; use a fresh generated folder')
    source=WORK/'chief/wide.net.xml.gz'
    if not (w/'west.net.xml.gz').exists():split(source,w/'west.net.xml.gz',wr,*west,'proposal_west')
    _,p=blocks(source);roads={attrs(t)['id']:E.fromstring(t) for g,t in p if g=='edge' and 'from' in attrs(t)}
    f=points(roads[er].find('lane').get('shape'));r=points(roads['-'+er].find('lane').get('shape'))[::-1]
    centre=[((a[0]+b[0])/2,(a[1]+b[1])/2) for a,b in zip(f,r)]
    length=sum(math.dist(a,b) for a,b in zip(centre,centre[1:]));_,pos=nearest(centre,tuple(east_near),length);east=point_at(centre,pos,length)
    if not (w/'split.net.xml.gz').exists():split(w/'west.net.xml.gz',w/'split.net.xml.gz',er,*east,'proposal_east')
    ends=[]
    for node,road in [('proposal_west',wr),('proposal_east',er)]:
        incoming=[road+'.a','-'+road+'.a'];outgoing=[road+'.b','-'+road+'.b']
        ni,no=('-extra_street','extra_street') if node=='proposal_west' else ('extra_street','-extra_street')
        ends.append(dict(node=node,turns=[[i,no] for i in incoming]+[[ni,o] for o in outgoing]))
    spec=dict(points=[west,bend,list(east)],lanes=1,speed=30/3.6,ends=ends)
    save(w/'street.json',spec)
    build(w/'split.net.xml.gz',w/'street.json',w/'B_drawn.net.xml.gz',w/'draw',allow_junction_trim=True)
    head,p=blocks(w/'B_drawn.net.xml.gz')
    write_map(w/'B.net.xml.gz',head,p)
    return spec




def car_checks(net,connections,folder):
    folder.mkdir(parents=True,exist_ok=True);results=[]
    for i,c in enumerate(connections):
        out=folder/str(i);out.mkdir(exist_ok=True)
        route=out/'routes.xml'
        signature=dict(net=digest(net),movement=dict(c))
        if (out/'verified.json').exists():
            saved=json.loads((out/'verified.json').read_text())
            if saved['signature']!=signature:raise ValueError('stale single-car result')
            ts=E.parse(out/'trips.xml').getroot().findall('tripinfo')
            assert digest(out/'trips.xml')==saved['tripinfo_sha256']
            assert digest(route)==saved['route_sha256']
            assert digest(out/'console.txt')==saved['console_sha256']
            assert 'collision' not in (out/'console.txt').read_text().lower()
            assert len(ts)==1 and float(ts[0].get('arrival'))>=0
            results.append(dict(c,arrival=ts[0].get('arrival')));continue
        if (out/'trips.xml').exists():raise ValueError('unverified historical single-car output; use a fresh folder')
        route.write_text(f'<routes><vType id="c" sigma="0"/><vehicle id="one" type="c" depart="0" departLane="{c["fromLane"]}" departPos="last" arrivalLane="{c["toLane"]}"><route edges="{c["from"]} {c["to"]}"/></vehicle></routes>')
        run([BIN/'sumo','-n',net,'-r',route,'--end','500','--threads','1','--no-step-log','true',
             '--time-to-teleport','-1','--collision.check-junctions','true','--tripinfo-output','trips.xml'],out)
        ts=E.parse(out/'trips.xml').getroot().findall('tripinfo')
        assert len(ts)==1 and float(ts[0].get('arrival'))>=0
        assert 'collision' not in (out/'console.txt').read_text().lower()
        save(out/'verified.json',dict(signature=signature,tripinfo_sha256=digest(out/'trips.xml'),route_sha256=digest(route),console_sha256=digest(out/'console.txt')))
        results.append(dict(c,arrival=ts[0].get('arrival')))
    return results


def audit_static(folder):
    """Rebuild byte proofs and corrected geometry, without running vehicles."""
    from make_one_way import make
    folder.mkdir(parents=True,exist_ok=False)
    one=folder/'one_way.net.xml.gz';wide=folder/'wide.net.xml.gz'
    b=folder/'B.corrected.net.xml.gz';full=folder/'B_full.corrected.net.xml.gz'
    make('/home/lane/data/v25p/working.net.xml.gz',one)
    old=json.loads((WORK/'one_way.net.xml.gz.proof.json').read_text())
    assert digest(one)==old['result_sha256']
    p=graft_difference(WORK/'after.net.xml.gz',WORK/'chief/wide.net.xml.gz',one,wide)
    assert digest(wide)==digest(WORK/'task2_static/wide_full.net.xml.gz')
    head,parts=blocks(WORK/'proposal/B_drawn.net.xml.gz');write_map(b,head,parts)
    q=graft_difference(WORK/'chief/wide.net.xml.gz',b,wide,full)
    save(HERE/'evidence/audit_maps.json',dict(status='VERIFIED static byte checks; corrected proposal NOT vehicle-tested',
         original_one_way_hash_reproduced=True,original_wide_hash_reproduced=True,wide_proof=p,corrected_B_proof=q))
    one.unlink();wide.unlink()
    print('Verified identical full one-way/wide hashes; separate corrected proposal maps built without simulation')


if __name__=='__main__':
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-dir',type=Path,required=True,help='fresh folder under work/one_way')
    folder=parser.parse_args().audit_dir.resolve()
    if not folder.is_relative_to(WORK):raise ValueError('outputs must stay under work/one_way')
    audit_static(folder)


