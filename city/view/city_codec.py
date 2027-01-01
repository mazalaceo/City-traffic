"""Lossless per-car differences; adjacent samples fit the gzip window."""
import struct
import math

MAGIC=b'CTD4'
TRIG=[math.floor(math.sin(math.radians(i/10))*10000+0.5) for i in range(3600)]
ORDER=(0,3,4,1,2,5,6,7,8)


def movement(previous,current,column):
    offset=0 if column==1 else 900
    a=TRIG[(previous[3]+offset)%3600]*previous[4]
    b=TRIG[(current[3]+offset)%3600]*current[4]
    return (a+b+50000)//100000


def varint(output,value):
    value=2*value if value>=0 else -2*value-1
    while value>=128:
        output.append((value&127)|128);value>>=7
    output.append(value)


def encode(frames):
    times=[t for t,_ in frames]
    tracks={}
    for i,(_,rows) in enumerate(frames):
        for row in rows:
            tracks.setdefault(row[0],[]).append((i,row[1:]))
    pieces=[]
    for id,track in sorted(tracks.items(),key=lambda item:(item[1][0][1][0],item[0])):
        start=0
        for j in range(1,len(track)+1):
            if j==len(track) or track[j][0]!=track[j-1][0]+1:
                pieces.append((id,track[start:j]));start=j
    output=bytearray(MAGIC+struct.pack('<HI',len(times),len(pieces)))
    output.extend(struct.pack('<'+'H'*len(times),*times))
    output.extend(struct.pack('<3600h',*TRIG))
    for id,track in pieces:
        output.extend(struct.pack('<HHH',id,track[0][0],len(track)))
    for column in ORDER:
        for id,track in pieces:
            previous=0
            for j,(_,row) in enumerate(track):
                step=row[column]-previous
                if column in (1,2) and j:step-=movement(track[j-1][1],row,column)
                varint(output,step)
                previous=row[column]
    return bytes(output)


def decode(data):
    if data[:4]!=MAGIC:
        raise ValueError('bad city data signature')
    n,pieces=struct.unpack_from('<HI',data,4)
    times=struct.unpack_from('<'+'H'*n,data,10)
    frames=[(t,[]) for t in times];offset=10+2*n
    trig=struct.unpack_from('<3600h',data,offset);offset+=7200
    if list(trig)!=TRIG:raise ValueError('different integer movement table')
    tracks=[]
    for _ in range(pieces):
        id,start,count=struct.unpack_from('<HHH',data,offset);offset+=6
        rows=[[0]*9 for _ in range(count)]
        tracks.append((id,start,rows))
    for column in ORDER:
        for id,start,rows in tracks:
            previous=0
            for j,row in enumerate(rows):
                value=shift=0
                while True:
                    b=data[offset];offset+=1;value|=(b&127)<<shift
                    if not b&128:break
                    shift+=7
                    if shift>35:raise ValueError('oversized difference')
                step=value//2 if not value&1 else -(value//2)-1
                if column in (1,2) and j:step+=movement(rows[j-1],row,column)
                previous+=step;row[column]=previous
    for id,start,rows in tracks:
        for j,row in enumerate(rows):frames[start+j][1].append(tuple([id]+row))
    if offset!=len(data):raise ValueError('trailing city bytes')
    return frames
