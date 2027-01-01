"""Which cars get green into a close pair of junctions under one light, and must wait for another green between them?
Diagnosis of our own ASSUMED light programs, SOFTWARE TEST. Use: python3 light_traps.py NET.net.xml.gz LEARNED_FOLDER (holds N_s42 and N_s7)"""
import collections, glob, gzip, re, sys
net,data=sys.argv[1:3]; t=gzip.open(net,'rt').read()
at=lambda s:dict(re.findall(r'(\w+)="([^"]*)"',s))
L={}; E={}
for m in re.finditer(r'<edge ([^>]*)>(.*?)</edge>',t,re.S):
    a=at(m[1]); E[a['id']]=a
    for l in re.findall(r'<lane ([^>]*?)/?>',m[2]): l=at(l); L[l['id']]=float(l['length'])
C=[at(x) for x in re.findall(r'<connection ([^>]*?)/?>',t)]
T={}
for m in re.finditer(r'<tlLogic ([^>]*)>(.*?)</tlLogic>',t,re.S): T[at(m[1])['id']]=(at(m[1]),[at(p) for p in re.findall(r'<phase ([^>]*?)/?>',m[2])])
by=collections.defaultdict(list)
for c in C: by[c['from']].append(c)
nxt={(c['from'],c['fromLane']):c for c in C if c['from'].startswith(':')}
def inside(c):
    s=0; v=c.get('via'); k=0
    while v and k<9:
        s+=L[v]; e,l=v.rsplit('_',1); n=nxt.get((e,l)); v=n.get('via') if n else None; k+=1
    return s
def green(c): return [p['state'][int(c['linkIndex'])] for p in T[c['tl']][1]]
ok=lambda e:e in E and not e.startswith(':')
cars=collections.Counter(); R=[data+'/%s/'%r for r in ('N_s42','N_s7')]; files=sorted(f for r in R for f in glob.glob(r+'day_0*/routes.rou.xml') if 16<=int(f.split('day_')[1][:3])<=20)
for f in files:
    for r in re.findall(r'edges="([^"]+)"',open(f).read()):
        r=r.split()
        for i in range(len(r)-2): cars[r[i],r[i+1],r[i+2]]+=1
print(len(files),'mornings of routes')
rows={}; other=0
for a in C:
    m=a['to']
    if not ok(a['from']) or not ok(m) or 'tl' not in a: continue
    for b in by[m]:
        if b['fromLane']!=a['toLane'] or 'tl' not in b: continue
        d=L[m+'_'+a['toLane']]
        if d>=7.5: continue
        if a['tl']!=b['tl']: other+=1; continue
        g,h=green(a),green(b); ins=[x in 'Gg' for x in g]; out=[x in 'Gg' for x in h]
        if not any(ins): continue
        n=len(g); dur=[float(p['duration']) for p in T[a['tl']][1]]
        both=any(x and y for x,y in zip(ins,out))
        last=max(i for i in range(n) if ins[i] and not ins[(i+1)%n]) if not all(ins) else 0
        w=0; k=(last+1)%n
        while not out[k] and w<999: w+=dur[k]; k=(k+1)%n
        key=(a['from'],m,b['to']); q=(both,w,'permissive' if 'G' not in h else '',inside(a)+d,a['tl'])
        if key not in rows or q[0]>rows[key][0]: rows[key]=q      # best lane counts
trap={k:v for k,v in rows.items() if not v[0]}
print('light paths over a middle road under 7.5 m, one shared light:',len(rows),'| never both green:',len(trap),'| other light in the middle (not judged):',other)
tls=collections.defaultdict(float)
for k,v in trap.items(): tls[v[4]]+=cars[k]/len(files)
print('lights with such paths:',len(tls),'| cars per morning on them:',round(sum(tls.values())))
node=collections.defaultdict(set)
for c in C:
    if 'tl' in c: node[c['tl']]|={E[c['from']].get('to')}
lifts=collections.Counter(); logs=[f for r in R for d in range(16,21) for f in (r+'day_%03d/sumo.log'%d,r+'chance1000_%d/sumo.log'%d,r+'chance2000_%d/sumo.log'%d)]; tot=0
where={x:tl for tl,s in node.items() for x in s}
for f in logs:
    for l in re.findall(r"Teleporting vehicle.*?lane='([^']+)'",open(f).read()):
        tot+=1; e=l.rsplit('_',1)[0]; x=E[e].get('to') if not e.startswith(':') else e[1:].rsplit('_',1)[0]; lifts[where.get(x)]+=1
print(len(logs),'mornings,',tot,'lifts; at lights with such paths',sum(lifts[x] for x in tls),'| at all other lights',sum(v for k,v in lifts.items() if k and k not in tls),'| no light',lifts[None])
print('lights in all',len(T))
for tl,n in sorted(tls.items(),key=lambda x:-lifts[x[0]])[:14]: print(tl[:60],'cars',round(n,1),'lifts',lifts[tl])
print('Sambuu:'); 
for k,v in rows.items():
    if v[4]=='joinedS_1653176512_200778676': print(k,'cars/morning',round(cars[k]/len(files),1),'| both green',v[0],'| then waits',v[1],'s',v[2],'| room',round(v[3],1),'m')
