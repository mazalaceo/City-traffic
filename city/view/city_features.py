"""Mapped junction surfaces and passenger turning paths, in small local scripts."""
import gzip,xml.etree.ElementTree as ET
from city_map import compact
from city_codec import varint
import base64

def features(net,roads,bounds=None,used=None):
    ends={};importance=[]
    for i,r in enumerate(roads):
        ends.setdefault(r[5],[]).append(i);ends.setdefault(r[6],[]).append(i)
        importance.append(r[4])
    road_index={r[0]:i for i,r in enumerate(roads)}
    junctions=[];turns=[];signals={};lane_ends={};center=[]
    def points(e):return [[round(float(v),1) for v in p.split(',')] for p in e.get('shape','').split()]
    def visible(p):return not bounds or any(bounds[0]<=x<=bounds[2] and bounds[1]<=y<=bounds[3] for x,y in p)
    with gzip.open(net) as f:
        for _,e in ET.iterparse(f):
            if e.tag=='lane':lane_ends[e.get('id')]=points(e)[-1]
            if e.tag=='edge':
                if e.get('id') in road_index and any(t in e.get('type','') for t in ('service','residential','living_street','track')):importance[road_index[e.get('id')]]=5
                if e.get('id').startswith(':'):
                    for lane in e.findall('lane'):
                        allow=lane.get('allow','').split();disallow=lane.get('disallow','').split()
                        p=points(lane)
                        if ('passenger' in allow or not allow) and 'passenger' not in disallow and visible(p) and (used is None or lane.get('id') in used):turns.append(p)
                if 'Сүхбаатар' in e.get('name',''):center.extend(points(e.findall('lane')[0]) if e.findall('lane') else [])
                e.clear()
            elif e.tag=='junction':
                p=points(e)
                if e.get('id') in ends and p and visible(p):junctions.append([p,ends[e.get('id')]])
                e.clear()
            elif e.tag=='connection':
                if e.get('tl') is not None:signals[e.get('tl')+':'+e.get('linkIndex')]=lane_ends[e.get('from')+'_'+e.get('fromLane')]
                e.clear()
            elif e.tag=='tlLogic':e.clear()
    junctions.sort(key=lambda row:row[0][0]);turns.sort(key=lambda p:p[0])
    data=bytearray();previous=[0,0]
    for shape in [p for p,_ in junctions]+turns:
        varint(data,len(shape))
        for point in shape:
            for axis in (0,1):
                value=round(point[axis]*10);varint(data,value-previous[axis]);previous[axis]=value
    packed=dict(shapes=base64.b64encode(data).decode('ascii'))
    return dict(globalShapes=True,surfaces=packed['shapes'],surface_roads=[edges for _,edges in junctions],turn_count=len(turns),importance=importance,signals=signals,startCenter=[(bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2] if bounds else [sum(p[0] for p in center)/len(center),sum(p[1] for p in center)/len(center)] if center else [33500,29500])
