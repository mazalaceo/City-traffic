"""Record failed SOFTWARE TEST comparisons without altering the old INVALID runs."""
import csv
import json
import xml.etree.ElementTree as ET
from common import HERE,save


def main():
    p=HERE/'evidence'
    rows=[json.loads(f.read_text()) for f in (p/'round2_runs').glob('*.json')]
    expected={(d,c,s) for d in ('D_s42','N_s42') for c in ('before','two','flare') for s in range(42016,42021)}
    if len(rows)!=30 or {(r['demand'],r['case'],r['seed']) for r in rows}!=expected:
        raise RuntimeError('Incomplete round-2 run grid')
    totals={c:sum(r['collisions'] for r in rows if r['case']==c) for c in ('before','two','flare')}
    report=dict(status='VERIFIED SOFTWARE TEST; both candidates FAIL safety',runs=30,collision_events=totals,
                comparison_valid=False,reason='New independent streams merge into one receiving lane without yielding; collisions observed.',
                old_runs='evidence/runs remain INVALID and untouched')
    save(p/'round2_verdict.json',report)
    for case in ('two','flare'):
        f=p/f'{case}_bytes.json';r=json.loads(f.read_text());r['admitted']=False;r['reason']=report['reason'];save(f,r)
    collisions=[]
    archive=p/'round2_collisions.csv'
    old_collisions=list(csv.DictReader(archive.open())) if archive.exists() else []
    for r in rows:
        source=HERE/'work/runs'/f'{r["demand"]}_{r["case"]}_{r["seed"]}'/'collisions.xml'
        if not source.exists():
            saved=[c for c in old_collisions if (c['demand'],c['case'],c['seed'])==(r['demand'],r['case'],str(r['seed']))]
            if len(saved)!=r['collisions']:raise RuntimeError('Collision archive mismatch')
            collisions.extend(saved)
            continue
        root=ET.parse(source).getroot()
        for c in root.findall('collision'):
            collisions.append(dict(demand=r['demand'],case=r['case'],seed=r['seed'],**c.attrib))
    fields=['demand','case','seed']+sorted(set().union(*(set(r) for r in collisions))-{'demand','case','seed'})
    with (p/'round2_collisions.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fields,lineterminator='\n');w.writeheader();w.writerows(collisions)
    f=p/'round2_summary.csv'
    with f.open() as stream:summary=list(csv.DictReader(stream))
    for r in summary:r.update(comparison_valid='false',reason='FAIL safety; see round2_verdict.json')
    with f.open('w',newline='') as stream:
        w=csv.DictWriter(stream,list(summary[0]),lineterminator='\n');w.writeheader();w.writerows(summary)
    print('VERIFIED round 2:',len(rows),'runs; collisions',totals,'; both candidates rejected')


if __name__=='__main__':main()
