"""Record final failed admission separately from archived, invalid comparisons."""
import csv
import json
import xml.etree.ElementTree as ET
from common import HERE,save
from study import summarize,CASES,SEEDS


def main():
    rows=[json.loads(p.read_text()) for p in sorted((HERE/'evidence/runs').glob('*.json'))]
    expected={(d,c,s) for d in ('D_s42','N_s42') for c in CASES for s in SEEDS}
    keys=[(r['demand'],r['case'],r['seed']) for r in rows]
    if len(keys)!=len(expected) or set(keys)!=expected:
        raise RuntimeError('Archived run grid has duplicate or missing runs')
    for r in rows:
        if r['scheduled']!=r['entered']+r['never_entered'] or r['entered']!=r['finished']+r['unfinished']:
            raise RuntimeError('Archived vehicle accounting fails')
        if abs(r['delay_s']/r['scheduled']-r['delay_per_scheduled_s'])>0.00001:
            raise RuntimeError('Archived delay arithmetic fails')
    summarize(rows,prefix='')
    verdict={}
    for case in ('two','flare'):
        check=json.loads((HERE/f'evidence/{case}_static_review.json').read_text())
        collisions=sum(r['collisions'] for r in rows if r['case']==case)
        verdict[case]=dict(admitted=False,geometry_errors=check['errors'],collisions=collisions,
                           load_warnings=check['new_warnings'],
                           physical_free_driving_times='UNKNOWN: disconnected geometry',
                           right_of_way='Index dimensions checked; physical conflict safety FAILED/UNKNOWN',
                           comparison='INVALID because geometry check failed')
    study=json.loads((HERE/'evidence/study.json').read_text())
    study.update(valid_comparison=False,reason='Post-run endpoint check invalidates both candidate comparisons.',
                 safety_pass=False,candidate_verdicts=verdict)
    save(HERE/'evidence/study.json',study)
    summary_path=HERE/'evidence/summary.csv'
    with summary_path.open() as f:
        summary_rows=list(csv.DictReader(f))
    for row in summary_rows:
        row['comparison_valid']='false'
        row['reason']='INVALID: candidate endpoint geometry failed'
    with summary_path.open('w',newline='') as f:
        writer=csv.DictWriter(f,list(summary_rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(summary_rows)
    save(HERE/'evidence/verdict.json',dict(status='VERIFIED SOFTWARE TEST failures; no correction admitted',
         candidates=verdict,baseline_collisions=sum(r['collisions'] for r in rows if r['case']=='before'),
         limitations='Five seeds per demand of one learned morning; cut boundaries omit queues, internal boundary time and feedback.'))
    collisions=[]
    archived_path=HERE/'evidence/collisions.csv'
    archived=[]
    if archived_path.exists():
        with archived_path.open() as f:
            archived=list(csv.DictReader(f))
    for r in rows:
        source=HERE/'work/runs'/f'{r["demand"]}_{r["case"]}_{r["seed"]}'/'collisions.xml'
        if source.exists():
            for c in ET.parse(source).getroot().findall('collision'):
                collisions.append(dict(demand=r['demand'],case=r['case'],seed=r['seed'],**c.attrib))
        else:
            saved=[c for c in archived if (c['demand'],c['case'],c['seed'])==(r['demand'],r['case'],str(r['seed']))]
            if len(saved)!=r['collisions']:
                raise RuntimeError('Archived collision list does not match run totals')
            collisions.extend(saved)
    fields=['demand','case','seed']+sorted(set().union(*(set(r) for r in collisions))-{'demand','case','seed'})
    with (HERE/'evidence/collisions.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fields,lineterminator='\n');writer.writeheader();writer.writerows(collisions)
    size=sum(p.stat().st_size for p in (HERE/'evidence').rglob('*') if p.is_file())
    assert size<2_000_000,size
    print('VERIFIED 30 runs; both candidates BLOCKED; comparisons INVALID; evidence bytes',size)


if __name__=='__main__':
    main()
