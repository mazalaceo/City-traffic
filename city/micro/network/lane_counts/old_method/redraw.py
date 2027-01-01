"""One complete local drawing; the unchanged-lane control must pass first."""
import copy
import gzip
import json
import math
import xml.etree.ElementTree as ET
from common import BIN,DATA,HERE,TARGET,attrs,blocks,opened,points,run,save,way,xml_text,digest

WORK=HERE/'work/redraw'
SOURCE=DATA/'v25p/working.net.xml.gz'


def length(ps):
    return sum(math.dist(a,b) for a,b in zip(ps,ps[1:]))


def split_index(ps,lanes=()):
    total=length(ps);eligible=[];distance=0
    for k in range(1,len(ps)-1):
        distance+=math.dist(ps[k-1],ps[k])
        if min(distance,total-distance)<30:continue
        from shapely.geometry import LineString,Point
        clear=True
        for lane in lanes:
            line=LineString(points(lane.get('shape')));place=line.project(Point(ps[k]))
            if min(place,line.length-place)<30:clear=False;break
        if clear:eligible.append((abs(distance-total/2),k))
    return min(eligible)[1] if eligible else None


def region(roads,controllers):
    core={j for i,e in roads.items() if way(i) in TARGET for j in (e.get('from'),e.get('to'))}
    while True:
        previous=set(core)
        for js in controllers.values():
            if js&core:core|=js
        for e in roads.values():
            ends={e.get('from'),e.get('to')}
            if len(ends&core)==1 and split_index(points(e.get('shape','')),e.findall('lane')) is None:core|=ends
        if core==previous:return core


def extract():
    WORK.mkdir(parents=True,exist_ok=True)
    roads={};nodes={};controllers={}
    for tag,text in blocks(SOURCE):
        a=attrs(text)
        if tag=='edge' and 'function' not in a:roads[a['id']]=ET.fromstring(text)
        elif tag=='junction' and not a['id'].startswith(':'):nodes[a['id']]=a
        elif tag=='connection' and not a['from'].startswith(':') and a.get('tl'):
            controllers.setdefault(a['tl'],set()).add(roads[a['from']].get('to'))
    core=region(roads,controllers)
    selected={i for i,e in roads.items() if {e.get('from'),e.get('to')}&core}
    if len(selected)==len(roads):raise RuntimeError('Boundary expansion reached the whole map; do not rebuild it')
    fringe={j for i in selected for j in (roads[i].get('from'),roads[i].get('to'))}-core
    lights={t for t,js in controllers.items() if js&core}
    def inside(i):return i.startswith(':') and i[1:].rsplit('_',1)[0] in core
    with opened(WORK/'before.net.xml','wt') as f:
        f.write('<?xml version="1.0"?>\n<net version="1.20" junctionCornerDetail="5" limitTurnSpeed="5.50">\n')
        for tag,text in blocks(SOURCE):
            a=attrs(text);keep=tag in ('location','type')
            if tag=='edge':keep=a['id'] in selected or inside(a['id'])
            elif tag=='junction':
                keep=a['id'] in core or (a['id'].startswith(':') and a['id'][1:].rsplit('_',2)[0] in core)
                if a['id'] in fringe:
                    incoming=[l for l in a.get('incLanes','').split() if l.rsplit('_',1)[0] in selected]
                    text=xml_text(ET.Element('junction',dict(id=a['id'],type='dead_end',x=a['x'],y=a['y'],incLanes=' '.join(incoming),intLanes='',shape=a.get('shape',''))));keep=True
            elif tag=='tlLogic':keep=a['id'] in lights
            elif tag=='connection':keep=inside(a['from']) or a['from'] in selected and roads[a['from']].get('to') in core
            if keep:f.write(text)
        f.write('</net>\n')
    result=run([BIN/'netconvert','-s','before.net.xml','--offset.disable-normalization','--plain-output-prefix','plain','--plain-output.lanes','true','-o','export.net.xml'],WORK)
    (WORK/'export.log').write_text(result.stdout+result.stderr)
    manifest=dict(status='VERIFIED MAPPED geometry',source_sha256=digest(SOURCE),core=sorted(core),selected=sorted(selected),fringe=sorted(fringe),whole_map_roads=len(roads),splits=[])
    trees={s:ET.parse(WORK/f'plain.{s}.xml') for s in ('nod','edg','con','tll')}
    # Clear every core node outline and every interior lane shape: one drawing owns them.
    for n in trees['nod'].getroot():
        if n.get('id') in core:n.attrib.pop('shape',None)
    eroot=trees['edg'].getroot();rename_in={};rename_out={};outer={}
    for e in list(eroot):
        if e.tag!='edge':continue
        i=e.get('id');old=roads[i];ends={old.get('from'),old.get('to')}
        if ends<=core:
            for l in e.findall('lane'):l.attrib.pop('shape',None)
            continue
        ps=points(old.get('shape'));k=split_index(ps,old.findall('lane'));p=ps[k]
        incoming=old.get('to') in core
        inner=copy.deepcopy(e);innerid=i+'.redraw';node='redraw_cut_'+i
        inner.set('id',innerid)
        a,b=ps[:k+1],ps[k:]
        fmt=lambda line:' '.join(f'{x:.5f},{y:.5f}' for x,y in line)
        inner.set('shape',fmt(b if incoming else a))
        e.set('shape',fmt(a if incoming else b))
        inner.set('from' if incoming else 'to',node);e.set('to' if incoming else 'from',node)
        trees['nod'].getroot().append(ET.Element('node',dict(id=node,x=str(p[0]),y=str(p[1]),type='priority',radius='0')))
        # The outer part's original lane coordinates are split by projection onto its lane.
        from shapely.geometry import LineString,Point
        from shapely.ops import substring
        preserved=copy.deepcopy(old);preserved.set('to' if incoming else 'from',node);preserved.set('shape',e.get('shape'))
        for l,il,ol in zip(e.findall('lane'),inner.findall('lane'),preserved.findall('lane')):
            line=LineString(points(ol.get('shape')));s=line.project(Point(p));part=substring(line,0,s) if incoming else substring(line,s,line.length)
            l.set('shape',fmt(part.coords));ol.set('shape',fmt(part.coords));ol.set('length',f'{part.length:.5f}')
            il.attrib.pop('shape',None)
        outer[i]=preserved
        eroot.append(inner)
        (rename_in if incoming else rename_out)[i]=innerid
        for lane in old.findall('lane'):
            n=lane.get('index');ET.SubElement(trees['con'].getroot(),'connection',dict({'from':i if incoming else innerid,'to':innerid if incoming else i,'fromLane':n,'toLane':n}))
        manifest['splits'].append(dict(edge=i,inner=innerid,node=node,point=list(p),shape_index=k,from_start_m=length(a),to_end_m=length(b),incoming=incoming))
    # Rename original crossing links independently at both ends.
    joins={(r['edge'],r['inner']) if r['incoming'] else (r['inner'],r['edge']) for r in manifest['splits']}
    for s in ('con','tll'):
        for c in trees[s].getroot():
            if c.tag!='connection' or (c.get('from'),c.get('to')) in joins:continue
            c.set('from',rename_in.get(c.get('from'),c.get('from')))
            if c.get('to') is not None:c.set('to',rename_out.get(c.get('to'),c.get('to')))
    for s,tree in trees.items():tree.write(WORK/f'redraw.{s}.xml',encoding='utf-8')
    result=run([BIN/'netconvert','-n','redraw.nod.xml','-e','redraw.edg.xml','-x','redraw.con.xml','-i','redraw.tll.xml','-t','plain.typ.xml','--offset.disable-normalization','true','--no-turnarounds','true','-o','redraw.net.xml'],WORK)
    (WORK/'build.log').write_text(result.stdout+result.stderr)
    with gzip.open(HERE/'evidence/redraw_area.json.gz.part','wt') as f:json.dump(manifest,f,separators=(',',':'))
    (HERE/'evidence/redraw_area.json.gz.part').replace(HERE/'evidence/redraw_area.json.gz')
    return manifest,outer


if __name__=='__main__':
    area,outer=extract()
    print('VERIFIED complete area:',len(area['core']),'crossings,',len(area['selected']),'roads,',len(area['splits']),'middle-road cuts')
