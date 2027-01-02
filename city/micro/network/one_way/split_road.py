"""Split both directions at one physical point; preserve all unrelated XML text."""
import argparse
import copy
import math
import re
import xml.etree.ElementTree as E
from common import attrs,blocks,replace,save,write_map
from move_ends import points,nearest,point_at,position


def halves(shape,pos,length):
    p=point_at(shape,pos,length);total=sum(math.dist(a,b) for a,b in zip(shape,shape[1:]));left=[];done=0
    for i,(a,b) in enumerate(zip(shape,shape[1:])):
        left.append(a);d=math.dist(a,b)
        if done+d>=pos/length*total-1e-8:
            def clean(line):
                return [q for j,q in enumerate(line) if j==0 or math.dist(q,line[j-1])>1e-9]
            return clean(left+[p]),clean([p]+shape[i+1:])
        done+=d
    raise ValueError('split outside line')


def split(source,target,edge,x,y,node='extra_join'):
    head,parts=blocks(source);texts={attrs(t)['id']:t for g,t in parts if g=='edge' and 'from' in attrs(t)}
    reverse=edge[1:] if edge.startswith('-') else '-'+edge
    if edge not in texts or reverse not in texts:raise ValueError('both directions required')
    if any(g=='junction' and attrs(t)['id']==node for g,t in parts):raise ValueError('junction already exists')
    if any(e+s in texts for e in (edge,reverse) for s in ('.a','.b')):raise ValueError('split piece id already exists')
    mapping={};newedges=[];incoming=[];links=[]
    for eid in (edge,reverse):
        old=E.fromstring(texts[eid]);lanes=old.findall('lane');cut=nearest(points(lanes[0].get('shape')),(x,y),float(lanes[0].get('length')))[1]
        length=float(lanes[0].get('length'))
        if not 0.1<cut<length-0.1:raise ValueError('split must be inside each directed edge')
        ids=(eid+'.a',eid+'.b');mapping[eid]=dict(first=ids[0],second=ids[1],cut=cut,length=length)
        for half in range(2):
            new=copy.deepcopy(old);new.set('id',ids[half]);new.set('to' if half==0 else 'from',node)
            if old.get('shape'):
                centre=points(old.get('shape'));cl=sum(math.dist(a,b) for a,b in zip(centre,centre[1:]));cp=nearest(centre,(x,y),cl)[1]
                a,b=halves(centre,cp,cl);new.set('shape',' '.join(f'{u:.6f},{v:.6f}' for u,v in (a,b)[half]))
            for i,l in enumerate(new.findall('lane')):
                ol=lanes[i];ll=float(ol.get('length'));cp=nearest(points(ol.get('shape')),(x,y),ll)[1]
                a,b=halves(points(ol.get('shape')),cp,ll)
                l.set('id',ids[half]+'_'+str(i));l.set('length',f'{(cp if half==0 else ll-cp):.8f}')
                l.set('shape',' '.join(f'{u:.6f},{v:.6f}' for u,v in (a,b)[half]))
                if half==0:
                    incoming.append(l.get('id'))
                    links.append(f'    <connection from="{ids[0]}" to="{ids[1]}" fromLane="{i}" toLane="{i}" dir="s" state="M" />\n')
            newedges.append(('edge','    '+E.tostring(new,encoding='unicode').strip()+'\n'))
    n=len(links);requests=''.join(f'        <request index="{i}" response="{"0"*n}" foes="{"0"*n}" cont="0" />\n' for i in range(n))
    junction=f'    <junction id="{node}" type="priority" x="{x}" y="{y}" incLanes="{" ".join(incoming)}" intLanes="" shape="{x-.1},{y-.1} {x+.1},{y-.1} {x+.1},{y+.1} {x-.1},{y+.1}">\n{requests}    </junction>\n'
    out=[];inserted=set()
    for tag,text in parts:
        if tag not in inserted:
            if tag=='edge':out+=newedges
            if tag=='junction':out.append((tag,junction))
            if tag=='connection':out.extend((tag,t) for t in links)
            inserted.add(tag)
        a=attrs(text)
        if tag=='edge' and a['id'] in mapping:continue
        if tag=='connection':
            for field,piece in [('from','second'),('to','first')]:
                if a[field] in mapping:text=replace(text,field,mapping[a[field]][piece])
        if tag=='junction':
            for eid,m in mapping.items():
                text=re.sub(r'(?<![\w.-])'+re.escape(eid)+r'_(\d+)(?=[ "])',lambda q:m['second']+'_'+q[1],text)
        out.append((tag,text))
    write_map(target,head,out);save(str(target)+'.split.json',mapping);return mapping


def remap(root,mapping):
    """Remap trip ends and inline vehicle routes in place, reporting each end."""
    rows=[]
    for v in root:
        if v.tag not in ('trip','vehicle'):continue
        if v.tag=='vehicle' and v.find('route') is None:raise ValueError('inline routes required; route references cannot be remapped safely')
        own_rows=[]
        route=v.find('route');oldroute=route.get('edges').split() if route is not None else None
        for field,posfield,start in [('from','departPos',True),('to','arrivalPos',False)]:
            eid=(oldroute[0] if start else oldroute[-1]) if oldroute else v.get(field)
            if eid not in mapping:continue
            m=mapping[eid];raw=v.get(posfield,'base' if start else 'max')
            pos=position(raw,m['length'],posfield)
            second=pos>=m['cut'];new=m['second'] if second else m['first'];offset=pos-m['cut'] if second else pos
            v.set(posfield,str(offset))
            if not oldroute:v.set(field,new)
            own_rows.append(dict(id=v.get('id'),end=field,old=eid,new=new,old_pos=pos,new_pos=offset))
        if route is not None:
            expanded=[]
            for i,eid in enumerate(oldroute):
                if eid not in mapping:expanded.append(eid);continue
                m=mapping[eid];pieces=[m['first'],m['second']]
                for r in own_rows:
                    if r['id']==v.get('id') and r['old']==eid:
                        if i==0 and r['end']=='from' and r['new']==m['second']:pieces=pieces[1:]
                        if i==len(oldroute)-1 and r['end']=='to' and r['new']==m['first']:pieces=pieces[:1]
                expanded+=pieces
            route.set('edges',' '.join(expanded))
        rows.extend(own_rows)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('source','target','edge'):p.add_argument(n)
    p.add_argument('x',type=float);p.add_argument('y',type=float);p.add_argument('--node',default='extra_join')
    print(split(**vars(p.parse_args())))
