"""Summarize both seed groups and package every passing drawing, choosing none."""
import csv
import gzip
import json
import shutil
import statistics
import xml.etree.ElementTree as ET
from common import HERE,save
from local_redraw import WORK
from local_handover import passing_cases


def write(name,rows):
    with (HERE/'evidence'/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)


def main():
    rows=[json.loads(f.read_text()) for f in (HERE/'evidence/local_measured').glob('*.json')]
    if len(rows)!=80:raise RuntimeError('Incomplete comparison grid')
    # Instrumentation must not change the reference run results.
    comparisons=[]
    for r in rows:
        if r['case'] not in ('before','control'):continue
        old=json.loads((HERE/f"evidence/local_runs/{r['demand']}_{r['case']}_{r['seed']}.json").read_text())
        ok=old['collisions']==r['collisions'] and old['delay_per_scheduled_s']==r['delay_per_scheduled_s'] and old['scheduled']==r['scheduled']
        comparisons.append(dict(demand=r['demand'],case=r['case'],seed=r['seed'],same=ok))
    save(HERE/'evidence/local_replay_check.json',comparisons)
    if not all(r['same'] for r in comparisons):raise RuntimeError('Instrumentation replay differs')
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:area=json.load(f)
    old=ET.parse(WORK/'before.net.xml').getroot();roads={e.get('id'):e for e in old.findall('edge') if not e.get('function')}
    approaches=sorted(i for i,e in roads.items() if e.get('to') in area['core'])
    summary=[];queues=[]
    for d in ('D_s42','N_s42'):
        for c in ('before','control','two','flare'):
            for start in (42016,45016):
                group=[r for r in rows if r['demand']==d and r['case']==c and start<=r['seed']<start+5]
                delays=[r['delay_per_scheduled_s'] for r in group];stuck=[r['stuck_cars'] for r in group]
                summary.append(dict(demand=d,case=c,first_seed=start,runs=len(group),scheduled=group[0]['scheduled'],delay_mean=statistics.mean(delays),delay_min=min(delays),delay_max=max(delays),stuck_mean=statistics.mean(stuck),stuck_min=min(stuck),stuck_max=max(stuck),collisions=sum(len(r['collisions']) for r in group),joining=sum(r['joining_collisions'] for r in group)))
                for e in approaches:
                    means=[r['queues'].get(e,{}).get('mean',0) for r in group];peaks=[r['queues'].get(e,{}).get('maximum',0) for r in group]
                    queues.append(dict(demand=d,case=c,first_seed=start,approach=e,mean=statistics.mean(means),mean_min=min(means),mean_max=max(means),peak_min=min(peaks),peak_max=max(peaks)))
    write('local_summary.csv',summary);write('local_queues.csv',queues)
    verdict=json.loads((HERE/'evidence/local_candidate_verdict.json').read_text());cases=passing_cases(verdict)
    for case in cases:
        with gzip.open(HERE/f'evidence/local_{case}_area.xml.gz','wb') as f:f.write((WORK/f'{case}.net.xml').read_bytes())
        new=ET.parse(WORK/f'{case}.net.xml').getroot();newroads={e.get('id'):e for e in new.findall('edge') if not e.get('function')}
        changed=[]
        for i,e in sorted(newroads.items()):
            previous=roads.get(i);changed.append(dict(edge=i,street=e.get('name','UNKNOWN'),old_lanes=len(previous.findall('lane')) if previous is not None else 'NEW',new_lanes=len(e.findall('lane')),reason='complete local redraw / boundary split; lane counts corrected only on sourced avenue'))
        write(f'local_{case}_changed_roads.csv',changed)
    save(HERE/'evidence/local_finish.json',dict(status='VERIFIED SOFTWARE TEST',runs=80,summary_rows=len(summary),queue_rows=len(queues),passing_cases=cases,replay_matches=all(r['same'] for r in comparisons)))
    print('VERIFIED final grid:',80,'passing:',cases,flush=True)


if __name__=='__main__':main()
