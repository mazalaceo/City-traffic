"""Fixed-seed reservoir of sixty originally unexplained observations."""
import gzip,json,random
from pathlib import Path
from collections import Counter
from city_reasons import chain
from record_city import save

def sample(raw):
    if Path('city/view/unknown-before.json').exists():
        print('VERIFIED frozen sixty preserved; no reselection');return
    rng=random.Random(2027);chosen=[];total=0;counts=Counter()
    for k in range(18):
        with gzip.open(raw/f'queries-{k}.jsonl.gz','rt') as f:
            for frame in map(json.loads,f):
                for id,e in sorted(frame['cars'].items()):
                    if e['wait']<=10:continue
                    resolved=chain(id,frame['cars']);counts[resolved['code']]+=1
                    if resolved['code']!=0:continue
                    total+=1;entry=dict(time=frame['time'],id=id,raw=e,chain=resolved,
                        head=frame['cars'][resolved['chain'][-1]])
                    if len(chosen)<60:chosen.append(entry)
                    else:
                        j=rng.randrange(total)
                        if j<60:chosen[j]=entry
                    if id=='v32641' and frame['time']==2570:save(Path('city/view/example-before.json'),entry)
    save(Path('city/view/unknown-before.json'),dict(status='VERIFIED SOFTWARE TEST',seed=2027,
        population=total,root_counts=dict(counts),sample=chosen))
    print('VERIFIED before roots',dict(counts),'unknown population',total)
if __name__=='__main__':sample(Path('city/view/.work/city/raw'))
