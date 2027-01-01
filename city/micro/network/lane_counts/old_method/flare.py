"""ASSUMED 60 m of four-lane approach before the southern stop line."""
import copy
import math
import xml.etree.ElementTree as ET
from common import points

PREVIOUS = '1428339663~1'
LAST = '1428339670#1'
TAIL = PREVIOUS + '.tail60'
NODE = 'lane_counts_60m'
TAIL_LENGTH = 60.0 - 7.26 - 5.06  # VERIFIED original internal path and terminal edge lengths.


def split_line(text, fraction):
    line = points(text)
    total = sum(math.dist(a,b) for a,b in zip(line,line[1:]))
    wanted,done = total*fraction,0.0
    for k,(a,b) in enumerate(zip(line,line[1:])):
        size = math.dist(a,b)
        if done+size >= wanted and size:
            p = tuple(x+(y-x)*(wanted-done)/size for x,y in zip(a,b))
            fmt = lambda pts:' '.join(f'{x:.5f},{y:.5f}' for x,y in pts)
            return fmt(line[:k+1]+[p]),fmt([p]+line[k+1:]),p
        done += size
    raise ValueError('cannot split line')


def split_edge(edge, plain=False):
    prefix,tail = copy.deepcopy(edge),copy.deepcopy(edge)
    lane = edge.findall('lane')[0]
    length = float(lane.get('length','136.15'))
    fraction = (length-TAIL_LENGTH)/length
    prefix.set('to',NODE)
    tail.set('id',TAIL)
    tail.set('from',NODE)
    if edge.get('shape'):
        a,b,_ = split_line(edge.get('shape'),fraction)
        prefix.set('shape',a);tail.set('shape',b)
    for k,(left,right) in enumerate(zip(prefix.findall('lane'),tail.findall('lane'))):
        a,b,_=split_line(left.get('shape'),fraction)
        left.set('shape',a);right.set('shape',b)
        if not plain:
            right.set('id',TAIL+'_'+str(k))
            left.set('length',f'{length-TAIL_LENGTH:.2f}');right.set('length',f'{TAIL_LENGTH:.2f}')
    if plain:
        prefix.set('length',f'{length-TAIL_LENGTH:.2f}');tail.set('length',f'{TAIL_LENGTH:.2f}')
    middle=points(prefix.findall('lane')[1].get('shape'))[-1]
    other=points(prefix.findall('lane')[2].get('shape'))[-1]
    node=ET.Element('node',dict(id=NODE,x=f'{(middle[0]+other[0])/2:.5f}',
                              y=f'{(middle[1]+other[1])/2:.5f}',type='priority',radius='0'))
    return prefix,tail,node


def normalized(pair):
    a,b=pair
    if (a,b)==(PREVIOUS,TAIL):
        return None
    return (PREVIOUS if a==TAIL else a,PREVIOUS if b==TAIL else b)
