"""Store road shapes as exact integer differences, rather than decimal text."""
import base64

from city_codec import varint


def compact(meta):
    data=bytearray();roads=[]
    for road in meta['roads']:
        if road is None:
            varint(data,0);roads.append(None);continue
        varint(data,len(road[2]));previous=[0,0]
        for point in road[2]:
            for axis in (0,1):
                value=round(point[axis]*10)
                varint(data,value-previous[axis]);previous[axis]=value
        # The page needs names and shapes, not raw edge IDs or junction IDs.
        roads.append([None,road[1],None,road[3]])
    lanes=[None if lane is None else [':' if lane[0].startswith(':') else '',lane[1]] for lane in meta['lanes']]
    return {**meta,'roads':roads,'lanes':lanes,'raw_ids_in_browser':False,
            'shapes':base64.b64encode(data).decode('ascii')}


def restore(meta):
    if 'shapes' not in meta:return meta
    data=base64.b64decode(meta.pop('shapes'));offset=0
    def integer():
        nonlocal offset
        value=shift=0
        while True:
            byte=data[offset];offset+=1;value|=(byte&127)<<shift
            if not byte&128:break
            shift+=7
        return value//2 if not value&1 else -(value//2)-1
    for road in meta['roads']:
        count=integer()
        if road is None:
            if count:raise ValueError('shape without a road')
            continue
        previous=[0,0];points=[]
        for _ in range(count):
            previous=[previous[0]+integer(),previous[1]+integer()]
            points.append([v/10 for v in previous])
        road[2]=points
    if offset!=len(data):raise ValueError('extra geometry bytes')
    return meta
