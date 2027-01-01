"""Revisit the frozen sixty observations, without resampling favourable cases."""
import gzip,json
from collections import Counter
from pathlib import Path
from city_reasons import chain,observation
from record_city import save

def audit(raw):
    before=json.loads(Path('city/view/unknown-before.json').read_text());wanted={}
    for item in before['sample']:wanted.setdefault((item['time']-1)//300,[]).append(item)
    rows=[];counts=Counter()
    for k,items in wanted.items():
        times={i['time'] for i in items}
        with gzip.open(raw/f'queries-{k}.jsonl.gz','rt') as f:frames={r['time']:r for r in map(json.loads,f) if r['time'] in times}
        for item in items:
            f=frames[item['time']];result=chain(item['id'],f['cars']);head=f['cars'][result['chain'][-1]]
            counts[result['code']]+=1
            rows.append(dict(time=item['time'],id=item['id'],result=result,head=head,observation=observation(head)))
    save(Path('city/view/unknown-after.json'),dict(status='VERIFIED SOFTWARE TEST',seed=before['seed'],counts=dict(counts),sample=rows))
    observed=Counter()
    for row in rows:
        h=row['head']
        key='Known downstream blockage' if row['result']['code']==4 else 'Priority traffic present; cause unknown' if any(f[7] and not f[8] for f in h['foes']) else 'Standing car ahead; cause unknown' if h['leader'][0] and h['leader'][2]<0.1 else 'Cars alongside; cause unknown' if h.get('beside') else 'Recent entry; cause unknown' if h.get('age',1000)<15 else 'Other recorded constraints; cause unknown'
        observed[key]+=1
    names={0:'Cause not recorded',1:'Red light',3:'Giving way (recorded conflict)',4:'No space in chosen next lane',5:'Blocked needed lane',7:'Parking stop',8:'Priority traffic moving'}
    lines=['# Sixty frozen unknown observations','', 'VERIFIED (raw queries); SOFTWARE TEST. Fixed reservoir seed 2027. Each case is a car at one five-second observation, not an independent trip.','', '| Category | Before | After |','|---|---:|---:|']
    for code in sorted({0,*counts}):lines.append(f'| {names.get(code,str(code))} | {60 if code==0 else 0} | {counts[code]} |')
    after=json.loads(Path('city/view/city-proof.json').read_text())
    lines+=['','VERIFIED full-morning root observations (same positions/trips):','', '| Recorded constraint | Before | After |','|---|---:|---:|']
    for code in sorted({*map(int,before['root_counts']),*map(int,after['root_counts'])}):lines.append(f"| {names.get(code,str(code))} | {before['root_counts'].get(str(code),0)} | {after['root_counts'].get(str(code),0)} |")
    lines+=['','VERIFIED observation groups (overlap resolved in this displayed order): '+str(dict(observed)), '','ASSUMED: rules label observed constraints, not a unique physical cause. Walkers nearby or a recent insertion alone remain unknown.','', '| Second | Car | Head of queue | Recorded category | What is seen |','|---|---|---|---|---|']
    for row in sorted(rows,key=lambda r:(r['result']['code'],r['time'],r['id'])):
        lines.append(f"| {row['time']} | {row['id']} | {row['result']['chain'][-1]} | {names.get(row['result']['code'])} | {row['observation']} |")
    Path('city/view/UNKNOWN_REVIEW.md').write_text('\n'.join(lines)+'\n')
    print('VERIFIED frozen 60 before {unknown:60}; after',dict(counts),flush=True)
if __name__=='__main__':audit(Path('city/view/.work/city/raw'))
