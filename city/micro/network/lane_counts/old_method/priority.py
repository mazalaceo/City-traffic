"""Compare yielding for each ordered pair of represented lane links."""
import xml.etree.ElementTree as ET
from common import save,HERE


def indexed(root):
    nodes={j.get('id'):j for j in root.findall('junction')}
    roads={e.get('id'):e for e in root.findall('edge') if not e.get('function')}
    onward={(c.get('from')+'_'+c.get('fromLane'),c.get('to'),c.get('toLane')):c for c in root.findall('connection') if c.get('from').startswith(':')}
    out={}
    for c in root.findall('connection'):
        if c.get('from').startswith(':'):continue
        j=nodes[roads[c.get('from')].get('to')];names=j.get('intLanes','').split()
        chain=[];via=c.get('via')
        while via:
            chain.append(via);via=onward[via,c.get('to'),c.get('toLane')].get('via')
        matches=[names.index(l) for l in chain if l in names]
        if len(matches)!=1:raise ValueError('Cannot locate request index '+str(c.attrib))
        key=tuple(c.get(k) for k in ('from','to','fromLane','toLane'))
        out[key]=(j,matches[0])
    return out


def restore(original,drawn,mapping):
    old,new=indexed(original),indexed(drawn)
    correspondence={tuple(r['new']):tuple(r['old']) for r in mapping}
    for a,(j,i) in new.items():
        if a not in correspondence:continue
        old_j,old_i=old[correspondence[a]]
        for field in ('response','foes'):
            bits=list(j.findall('request')[i].get(field))
            for b,(other,k) in new.items():
                if other is not j or b not in correspondence:continue
                other_old,old_k=old[correspondence[b]]
                if other_old is not old_j:raise ValueError('Represented junction changed')
                bits[-1-k]=old_j.findall('request')[old_i].get(field)[-1-old_k]
            j.findall('request')[i].set(field,''.join(bits))


def compare(original,new,mapping):
    a,b=indexed(original),indexed(new);lookup={tuple(r['new']):tuple(r['old']) for r in mapping}
    differences=[];tested=0
    for x,(j,i) in b.items():
        if x not in lookup:continue
        oj,oi=a[lookup[x]]
        for y,(k,n) in b.items():
            if j is not k or y not in lookup:continue
            ok,on=a[lookup[y]];tested+=1
            before=oj.findall('request')[oi].get('response')[-1-on]
            after=j.findall('request')[i].get('response')[-1-n]
            if before!=after:differences.append(dict(link=list(x),other=list(y),before=before,after=after,reason='converter lane regrouping'))
    return dict(ordered_pairs=tested,differences=differences)


def new_uncontrolled_merges(original,new,mapping):
    old,current=indexed(original),indexed(new)
    represented={tuple(r['new']):tuple(r['old']) for r in mapping}
    conflicts=[]
    for a in represented:
        for b in represented:
            if a>=b or a[0]==b[0] or a[1::2]!=b[1::2]:continue
            oa,ob=represented[a],represented[b]
            ja,ia=old[oa];jb,ib=old[ob]
            if ja is not jb or oa[3]==ob[3]:continue
            ra=ja.findall('request')[ia];rb=ja.findall('request')[ib]
            if ra.get('response')[-1-ib]=='0' and rb.get('response')[-1-ia]=='0':
                conflicts.append(dict(link=list(a),other=list(b),reason='Previously separate receiving lanes now merge; neither represented link yielded.'))
    return conflicts
