"""Who stands inside or between the two junctions of Ikh Toiruu and Sambuu, for how long, and where was the car going?
SOFTWARE TEST. Use: python3 inside_waits.py FOLDER_WITH_REPLAYS (made by replay.py)"""
import gzip,json,sys,collections
W=sys.argv[1]+'/'
for r,k in (('N_s7_chance1000_17','bad'),('N_s7_chance2000_19','bad'),('N_s7_chance1000_20','bad'),('N_s7_chance2000_17','good'),('N_s7_day_019','good'),('N_s7_chance1000_16','good')):
    route={}; n=collections.Counter(); S={}; last={}; done=[]; kinds=collections.Counter()
    for l in gzip.open(W+r+'/trace.jsonl.gz','rt'):
        d=json.loads(l); kinds[d.get('kind')]+=1
        if d.get('kind')=='route': route[d['vehicle']]=d['edges']; continue
        t=d['time']
        for i,c in d['cars'].items():
            e=c['lane'].rsplit('_',1)[0]; v=c['speed']
            inner=e.startswith((':1653176512',':200778676')) or e in('356298468','-356298468')
            if inner and v<0.1:
                S.setdefault(i,[t,t,c['lane']]); S[i][1]=t
            elif i in S: done.append((i,*S.pop(i)))
    done+=[(i,*v) for i,v in S.items()]
    print('==',r,k,dict(kinds)); 
    for i,a,b,l in sorted([x for x in done if x[2]-x[1]>=20],key=lambda x:x[1])[:14]:
        q=route.get(i,[]); j=[x for x,e in enumerate(q) if e in('356298468','-356298468')]
        print('  ',i,'stands',a,'-',b,'=',b-a,'s on',l,'|',' > '.join(q[j[0]-1:j[0]+2]) if j else '(does not use the middle road) '+str([e for e in q if e in('356298476#1','81528773#4','356298472','1553860617')]))
    c=collections.Counter(); w=collections.defaultdict(list)
    for i,a,b,l in done:
        q=route.get(i,[]); j=[x for x,e in enumerate(q) if e in('356298468','-356298468')]
        m=' > '.join(q[j[0]-1:j[0]+2]) if j else 'not over the middle road'
        if b-a>=60: w[m].append(a)
    first=min((min(v),m) for m,v in w.items()) if w else None
    print('   waits of 60 s or more:',{m:len(v) for m,v in w.items()},'| first:',first)
