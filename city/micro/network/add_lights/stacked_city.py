"""How much road is drawn with the two directions on top of each other? Lane centre lines of opposite roads closer than a car is wide."""
import gzip,sys,math
import xml.etree.ElementTree as ET
from collections import defaultdict
import numpy as np
from scipy.spatial import cKDTree
net=sys.argv[1]; CAR=1.8; STEP=2.0
pts=[];meta=[];edges={}
for _,e in ET.iterparse(gzip.open(net)):
    if e.tag!='edge': continue
    if e.get('function') is None:
        edges[e.get('id')]=(e.get('name') or '?',e.get('type'),len(e.findall('lane')))
        for l in e.findall('lane'):
            if 'passenger' in (l.get('disallow') or '') or (l.get('allow') and 'passenger' not in l.get('allow')): continue
            sh=[tuple(map(float,p.split(',')[:2])) for p in l.get('shape').split()]
            for (ax,ay),(bx,by) in zip(sh,sh[1:]):
                d=math.dist((ax,ay),(bx,by)); n=max(1,round(d/STEP))
                for i in range(n):
                    f=(i+.5)/n; pts.append((ax+f*(bx-ax),ay+f*(by-ay))); meta.append((e.get('id'),l.get('id'),math.atan2(by-ay,bx-ax),d/n))
    e.clear()
P=np.array(pts); A=np.array([m[2] for m in meta]); tree=cKDTree(P)
bad=defaultdict(lambda: defaultdict(float)); tot=sum(m[3] for m in meta); badlen=0; stand=defaultdict(float)
hits=tree.query_ball_point(P,CAR)
for i,h in enumerate(hits):
    for j in h:
        if meta[j][0]!=meta[i][0] and math.cos(A[i]-A[j])<-0.94:
            badlen+=meta[i][3]; stand[meta[i][0]]+=meta[i][3]; break
byname=defaultdict(float)
for e,l in stand.items(): byname[edges[e][0]]+=l
print(net.split('/')[-2],f'lane length {tot/1000:.0f} km; on top of the opposite direction {badlen/1000:.2f} km ({100*badlen/tot:.2f} %), roads {len(stand)}')
for n,l in sorted(byname.items(),key=lambda x:-x[1])[:14]: print(f'  {l:7.0f} m  {n}')
