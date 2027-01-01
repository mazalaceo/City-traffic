"""Compare yielding for each ordered pair of represented lane links."""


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


def compare(original,new,mapping):
    a,b=indexed(original),indexed(new);lookup={tuple(r['new']):tuple(r['old']) for r in mapping}
    differences=[];tested=0
    groups={}
    for y,(j,n) in b.items():groups.setdefault(j,[]).append((y,n))
    for x,(j,i) in b.items():
        if x not in lookup:continue
        oj,oi=a[lookup[x]]
        for y,n in groups[j]:
            if y not in lookup:continue
            ok,on=a[lookup[y]];tested+=1
            before=oj.findall('request')[oi].get('response')[-1-on]
            after=j.findall('request')[i].get('response')[-1-n]
            if before!=after:differences.append(dict(link=list(x),other=list(y),before=before,after=after,reason='converter lane regrouping'))
    return dict(ordered_pairs=tested,differences=differences)


