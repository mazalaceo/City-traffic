"""Delay per car (lower and upper bound), unfinished cars and lifts of finished runs, from tripinfo.xml and sumo.log. SOFTWARE TEST.
Use: python3 noise_runs.py FOLDER_WITH_THE_RUNS noise_runs.csv. The delay bounds follow README.md: a lifted or unfinished car may have lost all its time since its planned start."""
import csv, glob, os, re, sys
from concurrent.futures import ProcessPoolExecutor
S, OUT = sys.argv[1:3]; END=5399.0
P=re.compile(r'<tripinfo id="([^"]+)" depart="([^"]+)"[^>]*?departDelay="([^"]+)" arrival="([^"]+)"[^>]*?timeLoss="([^"]+)"[^>]*?vaporized="([^"]*)"')
def one(a):
    run,d,k,f=a; x=open(f+'/tripinfo.xml').read(); log=open(f+'/sumo.log').read(); lifted=set(re.findall(r"Teleporting vehicle '([^']+)'",log)); n=lo=hi=un=0
    for i,dep,dd,arr,tl,vap in P.findall(x):
        dep,dd,arr,tl=map(float,(dep,dd,arr,tl)); n+=1; fin=arr>=0 and not vap; un+=not fin
        plan=dep-dd if dep>=0 else END-dd; got=END-plan
        low=dd if dep<0 else tl+dd
        lo+=low; hi+=low if fin and i not in lifted else max(low,got)
    return dict(run=run,morning=d,repeat=k,cars=n,lifts=len(re.findall('Teleporting vehicle',log)),not_finished=un,delay_low_s=round(lo/n,2),delay_high_s=round(hi/n,2))
jobs=[]
for r in('F_s42','F_s7','N_s42','N_s7','D_s42','D_s7'):
    for d in range(16,21):
        for k in(0,1000,2000):
            g=[q for q in (glob.glob(f'{S}/learn/*/{r}/day_{d:03}') if k==0 else [f'{S}/split/learned/{r}/chance{k}_{d}']) if os.path.exists(q+'/tripinfo.xml')]
            if len(g)!=1: print('files?',r,d,k,g)
            else: jobs.append((r,d,k,g[0]))
with ProcessPoolExecutor(4) as p: rows=list(p.map(one,jobs))
w=csv.DictWriter(open(OUT,'w',newline=''),rows[0]); w.writeheader(); w.writerows(rows); print(len(rows),{r['cars'] for r in rows})
