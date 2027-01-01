"""Compare the full rerun with retained earlier observations."""

import copy
import json
from common import HERE, checksum, dump


def main():
    out=HERE/'evidence'
    before=HERE/'.work/review_before'
    read=lambda root,name:json.loads((root/name).read_text())
    checks={}
    for name in ('inputs.json','inventory.json','translations.json'):
        checks[name]=read(before,name)==read(out,name)
    old,new=read(before,'drawings.json'),read(out,'drawings.json')
    for data in (old,new):
        for drawings in data.values():
            for result in drawings.values():
                result['city_patch'].pop('output_sha256')
    checks['drawing_observations']=old==new
    old,new=read(before,'isolation.json'),read(out,'isolation.json')
    checks['isolated_counts']=old['passed']==new['passed']==126 and new['trials']==126 and not new['failures']
    checks['isolated_csv_fingerprints']=[r['output_sha256'] for r in old['runs']]==[r['output_sha256'] for r in new['runs']]
    old=read(before,'demand_runs.json')['runs']
    new=read(out,'demand_runs.json')['runs']
    key=lambda r:(r['site'],r['morning'],r['seed'])
    previous={key(r):r for r in old}
    checks['all_30_cases']=len(new)==len(previous)==30 and {key(r) for r in new}==set(previous)
    differences=[]
    unchanged=True
    for row in new:
        earlier=previous[key(row)]
        for field,value in earlier.items():
            if field not in ('local_stop_examples','local_standing_300s') and row.get(field)!=value:
                unchanged=False
                differences.append(dict(case=key(row),field=field))
        if earlier['local_standing_300s']!=row['local_standing_300s'] or earlier['local_stop_examples']!=row['local_stop_examples']:
            differences.append(dict(case=key(row),field='local_stop_history',
                                    before_cars=earlier['local_standing_300s'],after_cars=row['local_standing_300s'],
                                    before_records=len(earlier['local_stop_examples']),after_records=len(row['local_stop_examples'])))
    checks['unchanged_other_demand_observations']=unchanged
    commands=read(out,'demand_runs.json')['commands']
    checks['resources']=all(r['available_mb']>=4000 and r['seconds']<1190 for r in commands)
    checks['overlaps_still_fail']=all(r['overlap_status']=='FAIL' for r in new)
    checks['insert_delay_present']=all('insertion_wait_300s' in r for r in new)
    dump(out/'review_comparison.json',dict(status='VERIFIED SOFTWARE TEST rerun comparison',
        checks=checks,differences=differences,
        definitions='Local history includes every local lane reached during a 300 s standing episode; distinct car totals count once.',
        code_sha256={p.name:checksum(p) for p in sorted(HERE.glob('*.py'))}))
    for name,passed in checks.items():
        print('VERIFIED review',name,'PASS' if passed else 'FAIL',flush=True)
    print('VERIFIED changed local-history cases',sum(r['field']=='local_stop_history' for r in differences))
    if not all(checks.values()):
        raise SystemExit('Review comparison has failures; inspect before making claims')


if __name__=='__main__':
    main()
