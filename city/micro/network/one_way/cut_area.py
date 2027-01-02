"""Cut the default rectangle and every planned visit touching it. No city simulation."""
import argparse
import collections
import copy
import gzip
import hashlib
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from pyproj import Transformer

from common import HERE, WORK, attrs, blocks, digest, opened, save, write_map
from make_one_way import prune
from move_ends import points, position, ring_roads, move_end


def intersects(shape, rect):
    """A line may cross a rectangle without having a point inside it."""
    xmin,ymin,xmax,ymax=rect
    for a,b in zip(shape,shape[1:]):
        lo,hi=0.0,1.0
        for p,q in [(-(b[0]-a[0]),a[0]-xmin),(b[0]-a[0],xmax-a[0]),
                    (-(b[1]-a[1]),a[1]-ymin),(b[1]-a[1],ymax-a[1])]:
            if p==0:
                if q<0:break
            elif p<0:lo=max(lo,q/p)
            else:hi=min(hi,q/p)
            if lo>hi:break
        else:
            if lo<=hi:return True
    return False


def rectangle(head,parts,centre=(47.8897,106.9098),extent=(1800,1900,2400,1300)):
    location=next(attrs(t) for tag,t in parts if tag=='location')
    ox,oy=map(float,location['netOffset'].split(','))
    transformer=Transformer.from_crs('EPSG:4326',location['projParameter'],always_xy=True)
    x,y=transformer.transform(centre[1],centre[0]);x+=ox;y+=oy
    west,east,south,north=extent
    return (x-west,y-south,x+east,y+north)


def network(source,target,rect=None,variant=None,variant_output=None):
    head,parts=blocks(source)
    if rect is None:rect=rectangle(head,parts)
    roads={attrs(t)['id']:attrs(t) for tag,t in parts if tag=='edge' and 'from' in attrs(t)}
    selected=set()
    for tag,text in parts:
        if tag=='edge' and attrs(text)['id'] in roads:
            e=ET.fromstring(text);shape=points(e.find('lane').get('shape'))
            if intersects(shape,rect):selected.add(e.get('id'))
    if not selected:raise ValueError('empty study area')
    kept,changes=prune(head,parts,roads.keys()-selected,cut=True)
    nodes={roads[e][k] for e in selected for k in ('from','to')}
    used_lights={attrs(t)['tl'] for tag,t in kept if tag=='connection' and 'tl' in attrs(t)}
    out=[]
    for tag,text in kept:
        a=attrs(text)
        if tag=='junction' and not a['id'].startswith(':') and a['id'] not in nodes:continue
        if tag=='tlLogic' and a['id'] not in used_lights:continue
        out.append((tag,text))
    write_map(target,head,out)
    info=dict(status='VERIFIED edge selection; ASSUMED whole-edge boundary envelope',
              rectangle=list(rect),selected=sorted(selected),roads=len(selected),nodes=len(nodes),
              source_sha256=digest(source),result_sha256=digest(target),changes=changes)
    save(str(target)+'.area.json',info)
    if variant:
        from variant import build
        if not variant_output:raise ValueError('variant file needs --variant-output')
        info['variant_B']=build(target,variant,variant_output,Path(target).parent/'variant_work')
    return info


def road_times(net):
    times,lengths={},{}
    with opened(net) as f:
        for _,e in ET.iterparse(f):
            if e.tag=='edge':
                if e.get('from'):
                    lane=e.find('lane');length=float(lane.get('length'))
                    lengths[e.get('id')]=length
                    times[e.get('id')]=length/float(lane.get('speed'))
                e.clear()
    return times,lengths


def vehicles(source):
    with opened(source) as f:
        context=ET.iterparse(f,events=('start','end'));_,root=next(context)
        for event,e in context:
            if event=='end' and e.tag=='vehicle':
                yield e
                root.clear()


def segments(line,selected):
    start=None
    for i,e in enumerate(line+[None]):
        if e in selected and start is None:start=i
        elif e not in selected and start is not None:
            yield start,i
            start=None


def measured_entries(source,selected):
    """Only matching route sequences can use recorded upstream exit times."""
    result={}
    for v in vehicles(source):
        routes=v.findall('.//route')
        if not routes:continue
        r=routes[-1];line=r.get('edges').split();exits=r.get('exitTimes','').split()
        if not any(e in selected for e in line):continue
        entries={}
        for a,b in segments(line,selected):
            value=float(v.get('depart','-1')) if a==0 else float(exits[a-1]) if a<=len(exits) else -1
            if value>=0:entries[a]=value
        result[v.get('id')]=(line,entries)
    return result


def demand(source,full_net,area_net,target,ledger,share=100,source_share=100,observed=None):
    if not 0<share<=source_share<=100:
        raise ValueError('share must be positive and cannot exceed source share')
    if Path(target).exists() or Path(ledger).exists():raise ValueError('refusing to overwrite demand')
    selected=set(json.loads(Path(str(area_net)+'.area.json').read_text())['selected'])
    times,lengths=road_times(full_net)
    actual=measured_entries(observed,selected) if observed else {}
    out,rows=[],[];counts=collections.Counter();source_cars=set();kept_cars=set()
    # Deterministic nested sampling in source order. No cloning of learned cars.
    for n,v in enumerate(vehicles(source)):
        counts['source_cars']+=1
        if int.from_bytes(hashlib.sha256(v.get('id').encode()).digest()[:8], 'big') / 2**64 >= share/source_share:continue
        counts['sampled_city_cars']+=1
        routes=v.findall('.//route')
        if not routes:raise ValueError('need inline assigned routes, not references')
        line=routes[-1].get('edges').split()
        visits=list(segments(line,selected))
        if not visits:continue
        source_cars.add(v.get('id'))
        elapsed=0.0;cumulative=[]
        for i,e in enumerate(line):
            if e not in times:raise ValueError('unknown source road '+e)
            cumulative.append(elapsed)
            distance=lengths[e]
            if i==0:distance-=position(v.get('departPos'),lengths[e],'departPos')
            elapsed+=max(0,distance)/lengths[e]*times[e]
        for j,(a,b) in enumerate(visits):
            seq,entries=actual.get(v.get('id'),(None,{}))
            if a==0:
                depart=float(v.get('depart'));rule='VERIFIED source scheduled origin departure'
                counts['source_origin_schedule']+=1
            elif seq==line and a in entries:
                depart=entries[a];rule='VERIFIED upstream exit; ASSUMED boundary entry proxy'
                counts['recorded_entry_times']+=1
            else:
                depart=float(v.get('depart'))+cumulative[a]
                rule='ASSUMED departure + external road lengths / posted speeds; internal time omitted'
                counts['assumed_entry_times']+=1
            carid=v.get('id') if len(visits)==1 else v.get('id')+'.visit'+str(j)
            car=ET.Element('trip',id=carid,depart=str(depart),**{'from':line[a],'to':line[b-1]})
            for key in ('type','color','speedFactor'):
                if key in v.attrib:car.set(key,v.get(key))
            car.set('departLane','best')
            car.set('departPos',v.get('departPos','base') if a==0 else 'base')
            car.set('departSpeed',v.get('departSpeed','0') if a==0 else '0')
            car.set('arrivalPos',v.get('arrivalPos','max') if b==len(line) else 'max')
            out.append(car);kept_cars.add(v.get('id'))
            bridge_south=any(e=='1321626622' for e in line[a:b])
            bridge_north=any(e=='40003556' for e in line[a:b])
            counts['planned_bridge_south_visits']+=bridge_south
            counts['planned_bridge_north_visits']+=bridge_north
            rows.append(dict(id=carid,source_id=v.get('id'),source_depart=v.get('depart'),
                             depart=depart,first=line[a],last=line[b-1],source_start_index=a,
                             source_stop_index=b,entry_rule=rule,planned_route=line[a:b]))
    assert source_cars==kept_cars
    out.sort(key=lambda v:(float(v.get('depart')),v.get('id')))
    root=ET.Element('routes');root.extend(out)
    ET.ElementTree(root).write(target,encoding='utf-8',xml_declaration=True)
    info=dict(status='SOFTWARE TEST; VERIFIED file extraction; ASSUMED entry rule where stated',
              share=share,source_share=source_share,distinct_cars=len(kept_cars),visits=len(out),
              dropped_visits=0,counts=dict(counts),source_sha256=digest(source),
              observed_sha256=digest(observed) if observed else None,rows=rows,
              trips_sha256=digest(target))
    with gzip.open(ledger,'wt') as f:json.dump(info,f)
    return {k:v for k,v in info.items() if k!='rows'}


def remap(trips,target,source_net,report):
    """Use exactly the same cut cars and times on a corrected ring."""
    from move_ends import move
    return move(trips,report,target,source_net)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    n=sub.add_parser('net');n.add_argument('source');n.add_argument('target');n.add_argument('--rect',nargs=4,type=float);n.add_argument('--variant');n.add_argument('--variant-output')
    d=sub.add_parser('trips')
    for name in ('source','full_net','area_net','target','ledger'):d.add_argument(name)
    d.add_argument('--share',type=float,default=100);d.add_argument('--source-share',type=float,default=100)
    d.add_argument('--observed')
    a=vars(p.parse_args());cmd=a.pop('cmd');result=(network if cmd=='net' else demand)(**a);print({k:v for k,v in result.items() if k!='selected'})


if __name__=='__main__':main()
