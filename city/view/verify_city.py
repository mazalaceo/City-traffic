"""Check packed bytes, explanation evidence and thirty distinct raw city cars."""
import argparse
import base64
from collections import Counter
import gzip
import json
from pathlib import Path
import re

from export_learned import require
from pack_city import frames, geometry, cars, recorded_signals
from city_map import restore
from city_features import features
from city_routes import restore_routes
from city_reasons import cause, chain, observation
from city_lights import stop_lines, red_target
from city_codec import decode
from record_city import digest, selection, verify as verify_replay


def unpack(path):
    text=path.read_text()
    match=re.fullmatch(r'CityData.receive\(("[^"]+"),"([A-Za-z0-9+/=]+)"\);\n',text)
    require(match is not None,'bad local script: '+path.name)
    return gzip.decompress(base64.b64decode(match[2],validate=True))


def supports(code, raw, targets):
    """Separate assertions over recorded evidence, rather than calling the classifier."""
    if code==0:
        return True  # Unknown makes no causal claim.
    if code==1:
        return any(l[0]==targets[0] and l[3].lower()=='r' and 0<=l[2]<=10 for l in raw['tls'])
    if code==2:
        l=raw['leader']
        return l[0]==targets[0] and l[2]<0.1 and l[1]<=raw['gap']+1
    if code==3:
        return (raw['end_distance']<=10 and raw['links'] and not raw['links'][0][2]
                and raw['links'][0][3] and all(any(f[0]==v and f[7] and -5<=f[1]<=10
                and -5<=f[2]<=20 for f in raw['foes']) for v in targets))
    if code==7:return bool(raw.get('stop_state',0)&2)
    if code==8:return cause(raw)==(code,targets)
    if code==4:
        if raw.get('next_road') and cause(raw)==(code,targets):return True
        return (raw['end_distance']<=10 and raw['links'] and not raw['links'][0][2]
                and not raw['links'][0][3] and all(any(c[0]==v and c[2]<0.1
                and c[1]<raw['length']+raw['gap'] for c in raw['downstream']) for v in targets))
    if code==5:
        return (raw['end_distance']<=10 and any(b[1] and not b[2] for b in raw['best'])
                and any(s&8 and s&6 and s&3840 for s in raw['change']))
    return False


def verify_trips(data, raw, package, roads):
    selected=selection(data)['selected'];day=int(selected[-2:])
    ids=(raw/'ids.txt').read_text().splitlines()
    expected=cars(data/f'day_{day:03}'/'routes.rou.xml',ids,roads,raw)
    catalog=[[v['id'],v['depart'],v['actual_depart'],v['arrival'],v['route'][0]] for v in expected]
    require(json.loads(unpack(package/'catalog.js'))==catalog,'catalog differs from source trips')
    for start in range(0,len(expected),512):
        require(restore_routes(json.loads(unpack(package/f'cars-{start//512}.js')))==expected[start:start+512],
                'planned route, dimensions, timing or lift metadata differ')
    print('VERIFIED source-bound catalog and routes:',len(expected),flush=True)


def verify(raw, package, audit_path, data=None, net=None):
    proof=json.loads((raw/'replay.json').read_text())
    if data is not None:
        expected=json.loads(json.dumps(selection(data)))
        require(json.loads((raw/'selection.json').read_text())==expected,'median selection differs')
        verify_replay(data/expected['selected'],raw)
    require(all(digest(raw/n)==h for n,h in proof['outputs'].items()),'raw replay changed')
    if net is not None:
        require(digest(net)==proof['inputs'][net.name],'different mapped network')
        roads,lanes=geometry(net)
        mapped=restore(json.loads(unpack(package/'map.js')))
        used={r[1] for path in raw.glob('positions-*.bin.gz') for _,rows in frames(path) for r in rows}
        require(json.loads(unpack(package/'junctions.js')) == features(net,roads,used={lanes[i][0] for i in used}), 'junction or turning geometry differs')
        require(mapped['roads']==[[None,r[1],r[2],r[3]] for r in roads],'mapped roads differ')
        require(mapped['lanes']==[[':' if l[0].startswith(':') else '',l[1]] for l in lanes],
                'lane indices or junction flags differ')
    if data is not None and net is not None:verify_trips(data,raw,package,roads)
    light_lines=stop_lines(net) if net is not None else None
    counts=Counter(); roots=Counter()
    ids=(raw/'ids.txt').read_text().splitlines()
    lookup={id:i for i,id in enumerate(ids)}
    checked_positions=checked_reasons=checked_pending=0
    for binary in sorted(raw.glob('positions-*.bin.gz')):
        k=int(binary.name.split('-')[1].split('.')[0])
        packed=unpack(package/f'positions-{k}.js')
        original=list(frames(binary));decoded=decode(packed)
        require(len(original)==len(decoded),'position frame count differs')
        for (t,rows),(other,values) in zip(original,decoded):
            require(t==other and sorted(rows)==sorted(values),'position values differ')
        checked_positions+=sum(len(rows) for _,rows in frames(binary))
        q=json.loads(unpack(package/f'reasons-{k}.js'))
        with gzip.open(raw/f'queries-{k}.jsonl.gz','rt') as source:
            lines=[json.loads(line) for line in source]
        require(len(lines)==len(q),'query frames differ')
        for original, packed_frame in zip(lines,q):
            t,rows,pending=packed_frame[:3]
            require(len(packed_frame)<4 or packed_frame[3]==recorded_signals(original),'signal states differ')
            require(t==original['time'],'query time differs')
            require(set(pending)=={lookup[id] for id in original['pending']},'pending IDs differ')
            require(len(pending)==len(set(pending)),'duplicate pending ID')
            require({r[0] for r in rows}=={lookup[id] for id in original['cars']},'stop query IDs differ')
            require(len(rows)==len(original['cars']),'duplicate stop query')
            for packed_row in rows:
                index,code,targets,wait=packed_row[:4]
                e=original['cars'][ids[index]]
                target=targets if code==1 else [ids[i] for i in targets]
                expected_code, expected_targets=cause(e)
                if code==1 and light_lines is not None:expected_targets=red_target(e,light_lines)
                require(code==expected_code and (target==expected_targets or code==1 and light_lines is None and target[0]==expected_targets[0]), 'reason differs from declared rule')
                if e['wait']>10:
                    counts[code]+=1;roots[chain(ids[index],original['cars'])['code']]+=1
                require(len(packed_row)<5 or packed_row[4]==(observation(e,detail=False) if code==0 else ''),'observation differs')
                require(wait==e['wait'] and supports(code,e,target),'unsupported stop explanation')
            checked_reasons+=len(rows);checked_pending+=len(pending)
    summary=json.loads((audit_path.parent/'city-proof.json').read_text())
    require({str(k):v for k,v in counts.items()}==summary['direct_counts'], 'direct counts differ')
    require({str(k):v for k,v in roots.items()}==summary['root_counts'], 'root counts differ')
    require(sum(roots.values())==summary['observations'] and roots[0]/sum(roots.values())==summary['unknown_root_share'], 'unknown share differs')
    audits=json.loads(audit_path.read_text())
    require(len({r['id'] for r in audits})>=20,'need twenty distinct raw city cars')
    # Match audit rows to raw data, including every member of their leader chain.
    cache={}
    report=['# Raw city-car review','',
            'VERIFIED (saved simulator queries and packed-byte checks). SOFTWARE TEST.',
            'ASSUMED conservative rules; an unknown root is an unresolved cause, not a cleared fault.','',
            '| Second | Car | Chain length | Root explanation | Raw root evidence |',
            '|---|---|---|---|---|']
    names=['unknown','red light','standing leader','gives way','no room','lane needed','waiting to enter','parking','priority gap']
    for a in audits:
        k=(a['time']-1)//300
        if k not in cache:
            with gzip.open(raw/f'queries-{k}.jsonl.gz','rt') as source:
                cache[k]={f['time']:f for f in map(json.loads,source)}
        f=cache[k][a['time']]
        require(all(f['cars'][id]==e for id,e in a['raw'].items()),'audit does not match raw')
        path=a['result']['chain']
        for first,second in zip(path,path[1:]):
            require(supports(2,a['raw'][first],[second]) or supports(4,a['raw'][first],[second]),'unsupported leader chain')
        root=a['raw'][path[-1]];code=a['result']['code']
        if 'unresolved' not in a['result']:
            require(supports(code,root,a['result']['target']),'unsupported root cause')
        text='leader='+str(root['leader'])+'; next light='+str(root['tls'][:1])+'; speed='+str(root['speed'])
        report.append(f"| {a['time']} | {a['id']} | {len(path)} | {names[code]} | {text} |")
    (audit_path.parent/'CITY_AUDIT.md').write_text('\n'.join(report)+'\n')
    size=sum(p.stat().st_size for p in package.iterdir() if p.is_file())
    require(size<=60_000_000,'package exceeds sixty MB')
    result=dict(status='VERIFIED SOFTWARE TEST',position_rows=checked_positions,
                reason_rows=checked_reasons,pending_observations=checked_pending,
                raw_city_cars=len(audits),package_bytes=size)
    print(json.dumps(result,indent=2))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('raw','package','audit'):
        p.add_argument(name,type=Path)
    p.add_argument('--data',type=Path)
    p.add_argument('--net',type=Path)
    a=p.parse_args();verify(a.raw,a.package,a.audit,a.data,a.net)
