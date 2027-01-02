"""Compose vehicle permissions along every internal and external lane path."""
import collections
import xml.etree.ElementTree as ET
from sumolib.net.lane import SUMO_VEHICLE_CLASSES, SUMO_VEHICLE_CLASSES_DEPRECATED
from model import Network, attrs

CLASSES=SUMO_VEHICLE_CLASSES-SUMO_VEHICLE_CLASSES_DEPRECATED


def allowed(a):
    yes=a.get('allow');no=a.get('disallow')
    tokens=set((yes or '').split())|set((no or '').split())
    if tokens-CLASSES-{'all'}:
        raise ValueError('unknown or deprecated vehicle permission needs review')
    result=set(CLASSES) if yes is None or yes=='all' else set(yes.split())
    if no=='all':return frozenset()
    return frozenset(result-set((no or '').split()))


def class_paths(parts,nodes):
    net=Network(parts);nodes=set(nodes);inner=net.inner(nodes)
    lanes={};inside=collections.defaultdict(list)
    for tag,text in parts:
        if tag=='edge':
            lanes.update({l.get('id'):allowed(l.attrib) for l in ET.fromstring(text).findall('lane')})
        elif tag=='connection' and attrs(text)['from'].startswith(':'):
            c=attrs(text);inside[c['from']+'_'+c['fromLane']].append(c)
    cache={}
    def over(c):
        key=tuple(sorted(c.items()))
        if key in cache:return cache[key]
        permitted=allowed(c)&lanes[c['from']+'_'+c['fromLane']]&lanes[c['to']+'_'+c['toLane']]
        if 'via' not in c:
            cache[key]=permitted;return permitted
        found=set();todo=[(c['via'],permitted)];seen=set()
        while todo:
            lane,classes=todo.pop();classes=classes&lanes[lane]
            if not classes or (lane,classes) in seen:continue
            seen.add((lane,classes))
            for nxt in inside[lane]:
                if (nxt['to'],nxt['toLane'])!=(c['to'],c['toLane']):continue
                keep=classes&allowed(nxt)
                if 'via' in nxt:todo.append((nxt['via'],keep))
                else:found.update(keep)
        cache[key]=frozenset(found)
        return cache[key]
    incoming={e for n in nodes for e in net.at[n]
              if net.edges[e]['to'] in nodes and net.edges[e]['from'] not in nodes}
    result=set()
    for entry in incoming:
        for lane in range(len(net.edges[entry]['lanes'])):
            first=str(lane);todo=[(entry,first,lanes[entry+'_'+first])];seen=set()
            while todo:
                edge,index,classes=todo.pop()
                if not classes or (edge,index,classes) in seen:continue
                seen.add((edge,index,classes))
                for c in net.next[edge]:
                    if c['fromLane']!=index:continue
                    keep=classes&over(c)
                    if c['to'] in inner:todo.append((c['to'],c['toLane'],keep))
                    else:result.update((entry,c['to'],first,c['toLane'],vclass) for vclass in keep)
    return result
