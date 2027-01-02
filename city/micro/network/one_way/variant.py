"""Add one explicitly described two-way street, patching only its two end crossings."""
import argparse
import collections
import json
import math
import re
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from common import BIN,attrs,blocks,digest,replace,run,save,write_map

NEW={'extra_street','-extra_street'}


def internal(eid,ends):
    return any(eid.startswith(':'+n+'_') for n in ends)


def build(source,description,target,work,allow_junction_trim=False):
    spec=json.loads(Path(description).read_text())
    if set(spec)!={'points','lanes','speed','ends'}:raise ValueError('need points, lanes, speed, ends only')
    if len(spec['ends'])!=2 or len(spec['points'])<2:raise ValueError('need two ends and at least two points')
    if type(spec['lanes']) is not int or spec['lanes']<1 or not math.isfinite(spec['speed']) or spec['speed']<=0:
        raise ValueError('invalid lane count or speed')
    if any(len(p)!=2 or not all(math.isfinite(v) for v in p) for p in spec['points']):
        raise ValueError('points must be finite x,y pairs')
    head,parts=blocks(source)
    roads={attrs(t)['id']:t for tag,t in parts if tag=='edge' and 'from' in attrs(t)}
    nodes={attrs(t)['id']:attrs(t) for tag,t in parts if tag=='junction'}
    ends={e['node'] for e in spec['ends']}
    if len(ends)!=2 or not ends<=nodes.keys():raise ValueError('two distinct existing junctions required')
    if NEW & roads.keys():raise ValueError('new street ids already exist')
    if any(nodes[n]['type']!='priority' for n in ends):
        raise ValueError('end crossings must be priority junctions; a signal needs an approved light programme')
    for endpoint,point in zip(spec['ends'],spec['points'][::len(spec['points'])-1]):
        a=nodes[endpoint['node']]
        if abs(float(a['x'])-point[0])>0.01 or abs(float(a['y'])-point[1])>0.01:
            raise ValueError('shape endpoints must match existing junction coordinates')
    incoming={e for e,t in roads.items() if attrs(t)['to'] in ends}
    incident={e for e,t in roads.items() if {attrs(t)['from'],attrs(t)['to']} & ends}
    for tag,t in parts:
        if tag=='roundabout' and set(attrs(t)['nodes'].split()) & ends:
            raise ValueError('roundabout endpoint needs a separate approved drawing')
    work=Path(work);work.mkdir(parents=True,exist_ok=True)
    edge_root=ET.Element('edges')
    first,last=[e['node'] for e in spec['ends']]
    for eid,start,end,shape in [('extra_street',first,last,spec['points']),('-extra_street',last,first,spec['points'][::-1])]:
        ET.SubElement(edge_root,'edge',id=eid,**{'from':start,'to':end},numLanes=str(spec['lanes']),
                      speed=str(spec['speed']),priority='1',shape=' '.join(f'{x},{y}' for x,y in shape))
    ET.ElementTree(edge_root).write(work/'extra.edg.xml')
    old_conn=[attrs(t) for tag,t in parts if tag=='connection' and attrs(t)['from'] in incoming]
    legal={(c['from'],c['to']) for c in old_conn}
    new_roads={'extra_street':(first,last),'-extra_street':(last,first)}
    all_ends={e:(attrs(t)['from'],attrs(t)['to']) for e,t in roads.items()}|new_roads
    for end in spec['ends']:
        if set(end)!={'node','turns'}:raise ValueError('each end needs node and turns')
        for pair in end['turns']:
            if len(pair)!=2 or not set(pair)&NEW:raise ValueError('each extra turn must use the new street')
            a,b=pair
            if a not in all_ends or b not in all_ends or all_ends[a][1]!=end['node'] or all_ends[b][0]!=end['node']:
                raise ValueError('turn does not meet its stated junction: '+str(pair))
            legal.add((a,b))
    con=ET.Element('connections')
    for node in ends:
        for a,(f,t) in all_ends.items():
            if t!=node:continue
            for b,(bf,bt) in all_ends.items():
                if bf==node and (a,b) not in legal:ET.SubElement(con,'delete',**{'from':a,'to':b})
    for c in old_conn:
        ET.SubElement(con,'connection',**{k:c[k] for k in ('from','to','fromLane','toLane')})
    for a,b in sorted(legal):
        if {a,b}&NEW:
            nf=spec['lanes'] if a in NEW else len(ET.fromstring(roads[a]).findall('lane'))
            nt=spec['lanes'] if b in NEW else len(ET.fromstring(roads[b]).findall('lane'))
            for lane in range(nf):
                ET.SubElement(con,'connection',**{'from':a,'to':b},fromLane=str(lane),toLane=str(min(lane,nt-1)))
    ET.ElementTree(con).write(work/'turns.con.xml')
    drawn=work/'drawing.net.xml'
    run([BIN/'netconvert','--sumo-net-file',Path(source).resolve(),'--edge-files',(work/'extra.edg.xml').resolve(),
         '--connection-files',(work/'turns.con.xml').resolve(),'--output-file',drawn.resolve(),
         '--offset.disable-normalization','true','--geometry.remove','false','--no-turnarounds','true'],work)
    _,drawing=blocks(drawn)
    dr={attrs(t)['id']:t for tag,t in drawing if tag=='edge' and 'from' in attrs(t)}
    actual={(attrs(t)['from'],attrs(t)['to']) for tag,t in drawing if tag=='connection' and attrs(t)['from'] in incoming|NEW}
    if actual!=legal:raise ValueError('converter added or lost an allowed movement: '+str(actual^legal))
    old_lane_pairs={(c['from'],c['to'],c['fromLane'],c['toLane']) for c in old_conn}
    new_lane_pairs={(a['from'],a['to'],a['fromLane'],a['toLane']) for tag,t in drawing if tag=='connection'
                    and (a:=attrs(t))['from'] in incoming and a['to'] not in NEW}
    if old_lane_pairs!=new_lane_pairs:raise ValueError('converter changed an existing lane movement')
    mask=None
    if allow_junction_trim:
        import sys
        sys.path.insert(0,'/opt/pylib')
        from shapely.geometry import Polygon,LineString
        from shapely.ops import unary_union
        mask=unary_union([Polygon([tuple(map(float,p.split(','))) for p in attrs(t)['shape'].split()]).buffer(.02) for g,t in drawing if g=='junction' and attrs(t)['id'] in ends])
    replacements={}
    for eid in incident:
        old=ET.fromstring(roads[eid]);new=ET.fromstring(dr[eid])
        ol,nl=old.findall('lane'),new.findall('lane')
        if len(ol)!=len(nl):raise ValueError('existing lane count changed')
        text=roads[eid]
        lanes=iter(zip(ol,nl))
        def lane(m):
            a,b=next(lanes)
            ap,bp=a.get('shape').split(),b.get('shape').split()
            if ap[1:-1]!=bp[1:-1]:
                if mask is None:raise ValueError('interior lane shape changed: '+eid)
                oldline=LineString([tuple(map(float,p.split(','))) for p in ap]).difference(mask)
                newline=LineString([tuple(map(float,p.split(','))) for p in bp]).difference(mask)
                if oldline.hausdorff_distance(newline)>.02 or abs(oldline.length-newline.length)>.05:raise ValueError('geometry outside new junction changed: '+eid)
            original=attrs(roads[eid])
            if original['from'] not in ends and math.dist(tuple(map(float,ap[0].split(','))),tuple(map(float,bp[0].split(','))))>.00001:raise ValueError('outer lane start moved: '+eid)
            if original['to'] not in ends and math.dist(tuple(map(float,ap[-1].split(','))),tuple(map(float,bp[-1].split(','))))>.00001:raise ValueError('outer lane end moved: '+eid)
            if float(a.get('speed'))!=float(b.get('speed')):raise ValueError('existing speed changed')
            return replace(replace(m[0],'shape',b.get('shape')),'length',b.get('length'))
        replacements[eid]=re.sub(r'<lane [^\n]*',lane,text)
    added=collections.defaultdict(list)
    replacement_nodes={}
    for tag,t in drawing:
        a=attrs(t)
        if tag=='edge' and (a['id'] in NEW or internal(a['id'],ends)):added['edge'].append((tag,t))
        elif tag=='junction' and a['id'] in ends:replacement_nodes[a['id']]=t
        elif tag=='junction' and internal(a['id'],ends):added['junction'].append((tag,t))
        elif tag=='connection' and (a['from'] in incoming|NEW or internal(a['from'],ends)):added['connection'].append((tag,t))
    out=[];inserted=set();unchanged=0
    for tag,t in parts:
        if tag in added and tag not in inserted:
            out.extend(added[tag]);inserted.add(tag)
        a=attrs(t);new=t
        if tag=='edge':
            if internal(a['id'],ends):continue
            if a['id'] in replacements:new=replacements[a['id']]
        elif tag=='junction':
            if internal(a['id'],ends):continue
            if a['id'] in replacement_nodes:new=replacement_nodes[a['id']]
        elif tag=='connection' and (a['from'] in incoming or internal(a['from'],ends)):continue
        if new==t:unchanged+=1
        out.append((tag,new))
    write_map(target,head,out)
    proof=dict(status='VERIFIED local byte patch SOFTWARE TEST; geometry ASSUMED from supplied proposal',
               source_sha256=digest(source),proposal_sha256=digest(description),result_sha256=digest(target),
               unchanged_elements=unchanged,changed_approaches=sorted(incident),end_junctions=sorted(ends),
               allowed_extra_turns=sorted([list(p) for p in legal if set(p)&NEW]))
    save(str(target)+'.proof.json',proof)
    return proof


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('source','description','target','work'):p.add_argument(n)
    print(build(**vars(p.parse_args())))
