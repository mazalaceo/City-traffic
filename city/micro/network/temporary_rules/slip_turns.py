"""Turns into or out of short slip roads (map class ..._link, one end at or near a light) that go left or sharply back. Right-turn slip roads normally allow none.
A hit is a place to CHECK, not an error. Use: python3 slip_turns.py MAP.net.xml.gz ROUTES.rou.xml OUT.csv   (numbers 120 m, 50 and 130 degrees: ASSUMED)"""
import sumolib,math,re,collections,sys,csv
from pyproj import Transformer
IT=Transformer.from_crs(32648,4326,always_xy=True)
n=sumolib.net.readNet(sys.argv[1],withPrograms=False); ox,oy=n.getLocationOffset()
U=collections.Counter()
for l in open(sys.argv[2]):
    m=re.search(r'edges="([^"]+)"',l)
    if m: e=m[1].split(); U.update(zip(e,e[1:]))
def head(e,end):
    s=e.getShape(); d=0; 
    if end: s=s[::-1]
    a=s[0]
    for b in s[1:]:
        d=math.hypot(b[0]-a[0],b[1]-a[1])
        if d>=8: break
    h=math.atan2(b[1]-a[1],b[0]-a[0]); return h+math.pi if end else h
base=lambda e:e.getID().lstrip('-').split('#')[0].split('~')[0]
L=collections.defaultdict(float)
for e in n.getEdges(): L[e.getID()[0]=='-',base(e)]+=e.getLength()
lights=[x.getCoord() for x in n.getNodes() if x.getType().startswith('traffic_light')]
rows=[]
for e in n.getEdges():
    if e.getFunction() or not e.allows('passenger'): continue
    nd=e.getToNode()
    if nd.getType().startswith('traffic_light'): continue
    for o,cs in e.getOutgoing().items():
        le,lo='_link' in e.getType(),'_link' in o.getType()
        if le==lo or not o.allows('passenger'): continue
        link=e if le else o
        if L[link.getID()[0]=='-',base(link)]>120: continue
        ang=math.degrees((head(o,0)-head(e,1)+math.pi)%(2*math.pi)-math.pi)          # + = left
        if ang<50 and ang>-130: continue
        x,y=nd.getCoord(); dl=min(math.hypot(x-a,y-b) for a,b in lights)
        if dl>120: continue
        lo_,la=IT.transform(x-ox,y-oy); rows.append((U[e.getID(),o.getID()],round(ang),e.getID(),o.getID(),round(la,5),round(lo_,5),round(dl),(e if lo else o).getName(),'into slip' if lo else 'out of slip'))
rows.sort(reverse=True); print(len(rows),'turns;',sum(r[0]>0 for r in rows),'used;',sum(r[0] for r in rows),'uses of 87841 trips')
with open(sys.argv[3],'w',encoding='utf-8',newline='') as f: w=csv.writer(f); w.writerow('modelled_cars angle_left_positive from_road to_road lat lon metres_to_light street kind'.split()); w.writerows(rows)
