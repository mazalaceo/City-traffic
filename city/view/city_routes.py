"""Exact integer differences for long planned routes."""
import base64
from city_codec import varint

def pack_routes(rows):
    result=[]
    for car in rows:
        if car is None:result.append(None);continue
        data=bytearray();previous=0
        for edge in car['route']:varint(data,edge-previous);previous=edge
        row={k:v for k,v in car.items() if k!='route'};row['route_packed']=base64.b64encode(data).decode();result.append(row)
    return result

def restore_routes(rows):
    for car in rows:
        if not car or 'route_packed' not in car:continue
        data=base64.b64decode(car.pop('route_packed'));values=[];value=shift=previous=0
        for b in data:
            value|=(b&127)<<shift
            if b&128:shift+=7;continue
            previous+=value//2 if not value&1 else -(value//2)-1
            values.append(previous);value=shift=0
        if shift:raise ValueError('truncated planned route')
        car['route']=values
    return rows
