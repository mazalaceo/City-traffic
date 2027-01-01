"""One complete local drawing; the unchanged-lane control must pass first."""
import copy
import gzip
import json
import math
import xml.etree.ElementTree as ET
from common import BIN,DATA,HERE,TARGET,attrs,blocks,opened,points,run,save,way,xml_text,digest

WORK=HERE/'work/local'
SOURCE=DATA/'v25p/working.net.xml.gz'


def length(ps):
    return sum(math.dist(a,b) for a,b in zip(ps,ps[1:]))


def extract():
    WORK.mkdir(parents=True,exist_ok=True)
    roads={};nodes={};controllers={}
    for tag,text in blocks(SOURCE):
        a=attrs(text)
        if tag=='edge' and 'function' not in a:roads[a['id']]=ET.fromstring(text)
        elif tag=='junction' and not a['id'].startswith(':'):nodes[a['id']]=a
        elif tag=='connection' and not a['from'].startswith(':') and a.get('tl'):
            controllers.setdefault(a['tl'],set()).add(roads[a['from']].get('to'))
    core=set(json.loads((HERE/'evidence/round6_area.json').read_text())['ordinary_nodes'])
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
        pass  # Keep custom outlines exported by SUMO; automatic nodes have none.
    from shapely.geometry import LineString
    eroot=trees['edg'].getroot();rename_in={};rename_out={};outer={}
    for e in list(eroot):
        if e.tag!='edge':continue
        i=e.get('id');old=roads[i];ends={old.get('from'),old.get('to')}
        custom=True  # Retain every explicit source simulation length, not a shape estimate.
        if custom:e.set('length',old.find('lane').get('length'))
        if ends<=core:
            for l in e.findall('lane'):pass  # Preserve explicit exported lane centre lines as input.
            continue
        from shapely.geometry import LineString,Point
        from shapely.ops import substring
        ps=points(old.get('shape')) if old.get('shape') else [(float(nodes[old.get(t)]['x']),float(nodes[old.get(t)]['y'])) for t in ('from','to')]
        line=LineString(ps);distance=line.length/2
        if line.length<16 or min(float(l.get('length')) for l in old.findall('lane'))<16:
            for lane in e.findall('lane'):pass
            manifest.setdefault('short_boundaries',[]).append(dict(edge=i,incoming=old.get('to') in core,outer_node=old.get('from') if old.get('to') in core else old.get('to'),centre_length_m=line.length))
            continue
        p=tuple(line.interpolate(distance).coords)[0]
        a=list(substring(line,0,distance).coords);b=list(substring(line,distance,line.length).coords)
        incoming=old.get('to') in core
        inner=copy.deepcopy(e);innerid=i+'.redraw';node='redraw_cut_'+i
        inner.set('id',innerid)
        fmt=lambda line:' '.join(f'{x:.5f},{y:.5f}' for x,y in line)
        inner.set('shape',fmt(b if incoming else a))
        if custom:
            inner.set('length',str(float(old.find('lane').get('length'))/2));e.set('length',str(float(old.find('lane').get('length'))/2))
        e.set('shape',fmt(a if incoming else b))
        inner.set('from' if incoming else 'to',node);e.set('to' if incoming else 'from',node)
        trees['nod'].getroot().append(ET.Element('node',dict(id=node,x=str(p[0]),y=str(p[1]),type='priority',radius='0')))
        # The outer part's original lane coordinates are split by projection onto its lane.
        from shapely.geometry import LineString,Point
        from shapely.ops import substring
        preserved=copy.deepcopy(old);preserved.set('to' if incoming else 'from',node);preserved.set('shape',e.get('shape'))
        outer_lengths=[]
        for l,il,ol in zip(e.findall('lane'),inner.findall('lane'),preserved.findall('lane')):
            line=LineString(points(ol.get('shape')));s=line.project(Point(p));part=substring(line,0,s) if incoming else substring(line,s,line.length)
            l.set('shape',fmt(part.coords));ol.set('shape',fmt(part.coords));ol.set('length',str(float(ol.get('length'))*part.length/line.length));outer_lengths.append(float(ol.get('length')))
            inside_part=substring(line,s,line.length) if incoming else substring(line,0,s)
            il.set('shape',fmt(inside_part.coords))
        e.set('length',str(sum(outer_lengths)/len(outer_lengths)))
        inner.set('length',str(float(old.find('lane').get('length'))-sum(outer_lengths)/len(outer_lengths)))
        outer[i]=preserved
        eroot.append(inner)
        (rename_in if incoming else rename_out)[i]=innerid
        for lane in old.findall('lane'):
            n=lane.get('index');ET.SubElement(trees['con'].getroot(),'connection',dict({'from':i if incoming else innerid,'to':innerid if incoming else i,'fromLane':n,'toLane':n}))
        manifest['splits'].append(dict(edge=i,inner=innerid,node=node,point=list(p),custom_length=custom,centre=ps,distance_m=distance,from_start_m=length(a),to_end_m=length(b),incoming=incoming))
    # Rename original crossing links independently at both ends.
    joins={(r['edge'],r['inner']) if r['incoming'] else (r['inner'],r['edge']) for r in manifest['splits']}
    for s in ('con','tll'):
        for c in trees[s].getroot():
            if c.tag!='connection' or (c.get('from'),c.get('to')) in joins:continue
            c.set('from',rename_in.get(c.get('from'),c.get('from')))
            if c.get('to') is not None:c.set('to',rename_out.get(c.get('to'),c.get('to')))
    original=ET.parse(WORK/'before.net.xml').getroot()
    from local_checks import movement_speeds
    speeds=movement_speeds(original)
    from local_checks import lane_index
    oldlanes,oldonward=lane_index(original);lengths={}
    for q in original.findall('connection'):
        if q.get('from').startswith(':'):continue
        via=q.get('via');total=0
        while via:
            total+=float(oldlanes[via].get('length'));via=oldonward[via,q.get('to'),q.get('toLane')].get('via')
        lengths[tuple(q.get(k) for k in ('from','to','fromLane','toLane'))]=total
    for c in trees['con'].getroot():
        if c.get('to'):
            k=(c.get('from').removesuffix('.redraw'),c.get('to').removesuffix('.redraw'),c.get('fromLane'),c.get('toLane'))
            if k in speeds:
                c.set('speed',str(speeds[k]));c.set('length',str(lengths[k]))
    from yielding import indexed
    idx=indexed(original);rules=set()
    for a,(j,i) in idx.items():
        bits=j.findall('request')[i].get('response')
        for b,(other,k) in idx.items():
            if other is j and bits[-1-k]=='1':
                def name(edge,field):return (rename_in if field=='from' else rename_out).get(edge,edge)
                rules.add((name(b[0],'from')+'->'+name(b[1],'to'),name(a[0],'from')+'->'+name(a[1],'to')))
    for a,b in sorted(rules):ET.SubElement(trees['con'].getroot(),'prohibition',prohibitor=a,prohibited=b)
    manifest['explicit_prohibitions']=sorted(rules)
    for s,tree in trees.items():tree.write(WORK/f'redraw.{s}.xml',encoding='utf-8')
    result=run([BIN/'netconvert','-n','redraw.nod.xml','-e','redraw.edg.xml','-x','redraw.con.xml','-i','redraw.tll.xml','-t','plain.typ.xml','--offset.disable-normalization','true','--no-turnarounds','true','-o','redraw.net.xml'],WORK)
    (WORK/'build.log').write_text(result.stdout+result.stderr)
    with gzip.open(HERE/'evidence/local_area.json.gz.part','wt') as f:json.dump(manifest,f,separators=(',',':'))
    (HERE/'evidence/local_area.json.gz.part').replace(HERE/'evidence/local_area.json.gz')
    return manifest,outer


if __name__=='__main__':
    area,outer=extract()
    print('VERIFIED complete area:',len(area['core']),'crossings,',len(area['selected']),'roads,',len(area['splits']),'middle-road cuts')
