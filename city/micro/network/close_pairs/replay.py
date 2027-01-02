"""Rerun every saved baseline SOFTWARE TEST without overwriting its evidence."""
import gzip
import json
import xml.etree.ElementTree as ET
from model import HERE,digest,save
from process import simulate
from evaluate import fingerprint,summarize


def replay():
    evidence=HERE/'evidence';work=HERE/'.work'
    selection=json.loads((evidence/'selection.json').read_text())
    completed=[]
    for group in selection['groups']:
        gid=group['id'];case=work/gid
        net=case/'before.net.xml.gz';routes=case/'before.rou.xml'
        scheduled={v.get('id'):float(v.get('depart')) for v in ET.parse(routes).getroot().findall('vehicle')}
        for seed in selection['seeds']:
            original=case/'evaluation'/f'before_{seed}'
            old=json.loads((original/'result.json').read_text())
            expected=fingerprint(net,routes)|dict(seed=seed,end=old['end_s'])
            if old['inputs']!=expected:raise ValueError('original inputs changed')
            folder=work/'review_replays'/gid/str(seed)
            target=folder/'result.json'
            context=dict(inputs=expected,original=digest(original/'result.json'),
                         replay_code=digest(HERE/'replay.py'))
            if target.exists():
                result=json.loads(target.read_text())
                if result['context']!=context:raise ValueError('stale replay')
                if digest(folder/'cars.json.gz')!=result['cars_sha256']:raise ValueError('damaged replay cars')
            else:
                result=simulate(net,routes,folder,seed,old['end_s'])
                if result['returncode']:raise ValueError('replay SUMO failure')
                result,rows=summarize(result,scheduled,old['end_s'])
                with gzip.open(original/'cars.json.gz','rt') as f:previous=json.load(f)
                if digest(original/'cars.json.gz')!=old['cars_sha256']:raise ValueError('damaged original cars')
                fields=('counts','unfinished','lockup_screen','waiting_to_enter_s','delay_on_road_s',
                        'collision_count','collision_places','warnings')
                differences=[k for k in fields if result[k]!=old[k]]
                if {r[0]:r[1:] for r in rows}!={r[0]:r[1:] for r in previous}:differences.append('per_car')
                with gzip.open(folder/'cars.json.gz.tmp','wt') as f:json.dump(rows,f,separators=(',',':'))
                (folder/'cars.json.gz.tmp').replace(folder/'cars.json.gz')
                result.update(context=context,differences=differences,cars_sha256=digest(folder/'cars.json.gz'))
                save(target,result)
            completed.append(dict(group=gid,seed=seed,differences=result['differences'],
                                  wall_s=result['wall_s']))
            for name in ('tripinfo.xml','collisions.xml','console.txt'):(folder/name).unlink(missing_ok=True)
            save(evidence/'replay_review.json',dict(status='VERIFIED SOFTWARE TEST replay',
                 completed=len(completed),expected=480,runs=completed))
            if seed%10==0:print('Replay',gid,seed,'saved;',len(completed),'of 480',flush=True)
    print('Replay complete:',len(completed),'runs;',sum(bool(r['differences']) for r in completed),'mismatches',flush=True)


if __name__=='__main__':replay()
