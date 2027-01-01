"""Audit completed records and publish all approach queue spreads."""
import csv
import json
import xml.etree.ElementTree as ET
from common import HERE,save


def main():
    p=HERE/'evidence';rows=[json.loads(f.read_text()) for f in (p/'round3_runs').glob('*.json')]
    expected={(d,'before',s) for d in ('D_s42','N_s42') for s in range(42021,42031)}|{(d,c,s) for d in ('D_s42','N_s42') for c in ('before','two','flare') for s in range(42016,42021)}
    if len(rows)!=50 or {(r['demand'],r['case'],r['seed']) for r in rows}!=expected:raise RuntimeError('Incomplete 50-run grid')
    core=set(json.loads((p/'cutout.json').read_text())['core'])
    metadata_path=p/'round3_edge_metadata.json'
    if all((HERE/f'work/{c}.net.xml').exists() for c in ('before','two','flare')):
        metadata={c:{e.get('id'):dict(e.attrib) for e in ET.parse(HERE/f'work/{c}.net.xml').getroot().findall('edge') if not e.get('function')} for c in ('before','two','flare')}
        save(metadata_path,metadata)
    else:metadata=json.loads(metadata_path.read_text())
    by_case={c:{i:ET.Element('edge',a) for i,a in es.items()} for c,es in metadata.items()}
    summary=[];queues=[];events=[]
    for r in rows:
        if r['scheduled']!=r['entered']+r['never_entered'] or r['entered']!=r['finished']+r['unfinished']:raise RuntimeError('Vehicle accounting fails')
        for c in r['collisions']:events.append(dict(demand=r['demand'],case=r['case'],seed=r['seed'],**c))
    for demand in ('D_s42','N_s42'):
        extra=[r for r in rows if r['demand']==demand and r['seed']>=42021]
        limit=max(len(r['collisions']) for r in extra)
        for case in ('before','two','flare'):
            rs=[r for r in rows if r['demand']==demand and r['case']==case and r['seed']<=42020]
            total=sum(len(r['collisions']) for r in rs);merge=sum(r['merge_collisions'] for r in rs)
            summary.append(dict(demand=demand,case=case,collision_total=total,merge_collision_total=merge,baseline_limit=limit,passed=merge==0 and total<=limit,
                delay_min=min(r['delay_per_scheduled_s'] for r in rs),delay_max=max(r['delay_per_scheduled_s'] for r in rs),delay_mean=sum(r['delay_per_scheduled_s'] for r in rs)/5,
                stuck_min=min(r['stuck_cars'] for r in rs),stuck_max=max(r['stuck_cars'] for r in rs),unfinished_share_min=min(r['unfinished_share'] for r in rs),unfinished_share_max=max(r['unfinished_share'] for r in rs)))
            for edge,e in sorted(by_case[case].items()):
                means=[r['queues'].get(edge,dict(mean=0))['mean'] for r in rs];peaks=[r['queues'].get(edge,dict(maximum=0))['maximum'] for r in rs]
                queues.append(dict(demand=demand,case=case,approach=edge,enters_core=e.get('to') in core or e.get('to')=='lane_counts_60m',
                                   mean_min=min(means),mean_max=max(means),maximum_min=min(peaks),maximum_max=max(peaks)))
    for name,data in [('round3_summary.csv',summary),('round3_queues.csv',queues),('round3_collisions.csv',events)]:
        fields=list(data[0]) if data else ['case']
        with (p/name).open('w',newline='') as f:
            w=csv.DictWriter(f,fields,lineterminator='\n');w.writeheader();w.writerows(data)
    save(p/'round3_verdict.json',dict(status='VERIFIED SOFTWARE TEST only; no real traffic exam',summary=summary,
         rule='Per demand: no merge-location collision, five-seed total <= largest single run among ten extra baseline seeds.',
         expected_runs=50,queue_definition='FCD speed <=0.1 m/s, summed per external edge each second; absent edge means zero',
         stuck_definition='each entered vehicle counted once after 300 consecutive halted samples; roughly five minutes, one-second resolution'))
    print('VERIFIED complete 50-run grid; every case edge reported, queue rows',len(queues))
    for r in summary:print(r,flush=True)


if __name__=='__main__':main()
