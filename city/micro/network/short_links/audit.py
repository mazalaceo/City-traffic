"""Load warnings and route translation audits, independent of traffic scores."""

from collections import Counter
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

from common import BIN, HERE, SITES, Network, blocks, checksum, dump, elements, vehicles
from trials import memory_available, relative, reproduction_gate
from drawing import preserved_road, require


def load_check(net):
    available=memory_available()
    command=[str(BIN/'sumo'),'-n',str(net),'--begin','0','--end','0','--threads','1',
             '--no-step-log','true','--time-to-teleport','-1',
             '--collision.check-junctions','true','--collision.action','warn']
    result=subprocess.run(command,capture_output=True,text=True,timeout=1190)
    messages=[line.strip() for line in (result.stdout+result.stderr).splitlines()
              if line.startswith(('Warning:','Error:'))]
    # Record roles, not machine-specific data paths.
    recorded=command[:];recorded[2]='SOURCE_MAP' if net.is_absolute() else str(net)
    return dict(command=recorded,available_mb=available,returncode=result.returncode,messages=messages)


def audit(data,out,work):
    source=data/'v25p/working.net.xml.gz'
    source_pairs=set()
    for e in elements(source):
        if e.tag=='connection' and not e.get('from').startswith(':'):
            source_pairs.add((e.get('from'),e.get('to')))
    drawings=json.loads((out/'drawings.json').read_text())
    demand=json.loads((out/'demand_runs.json').read_text())['runs']
    original_events=json.loads((out/'source_site_lifts.json').read_text())
    inventory=json.loads((out/'inventory.json').read_text())
    seeds={int(r['morning'].rsplit('_',1)[1]):int(r['options']['seed'])
           for r in inventory['route_mornings'] if r['morning'].startswith('N_s42_')}
    gates={site:reproduction_gate(site,[r for r in demand if r['site']==site],original_events,seeds)
           for site in SITES}
    dump(out/'reproduction.json',gates)
    models={}
    baseline=load_check(source)
    loads={'source':baseline}
    for site,nodes in SITES.items():
        old=Network(work/site/'site.net.xml')
        local_pairs={(c.get('from'),c.get('to')) for c in old.connections if c.get('from') in old.normal}
        for kind in ('room','joined'):
            candidate=Network(work/site/f'{kind}.local.net.xml')
            patch=json.loads((out/f'{site}_{kind}_patch.json').read_text())
            checked_roads=0
            for replacement in patch['replacements']:
                if replacement['key'][0]!='edge' or replacement['text'] is None:
                    continue
                edge=ET.fromstring(replacement['text'])
                if edge.get('from'):
                    original=old.normal[edge.get('id')]
                    preserved_road(original,edge,original.get('from') in nodes,original.get('to') in nodes)
                    checked_roads+=1
            pairs={(c.get('from'),c.get('to')) for c in candidate.connections if c.get('from') in candidate.normal}
            removed={k for k,e in old.normal.items() if kind=='joined' and e.get('from') in nodes and e.get('to') in nodes}
            models[site,kind]=(source_pairs-local_pairs)|pairs,removed
            target=work/drawings[site][kind]['city_file']
            checked=load_check(Path(relative(target)))
            before,after=Counter(baseline['messages']),Counter(checked['messages'])
            checked['new_messages']=list((after-before).elements())
            checked['missing_messages']=list((before-after).elements())
            checked['preserved_incident_roads']=checked_roads
            checked['passes']=checked['returncode']==0 and not checked['new_messages']
            loads[site+'_'+kind]=checked
            print('VERIFIED load',site,kind,'exit',checked['returncode'],'new messages',len(checked['new_messages']),flush=True)
    translations=[]
    for family in ('N_s42','N_s7','D_s42'):
        for day in range(16,21):
            route=data/'learned'/family/f'day_{day:03}/routes.rou.xml'
            route_hash=checksum(route)
            totals={k:Counter() for k in models}
            examples={k:[] for k in models}
            baseline_bad=0;cars=0
            for car in vehicles(route):
                if car.tag!='vehicle':
                    continue
                cars+=1
                path=car.find('route').get('edges').split()
                baseline_bad+=any(pair not in source_pairs for pair in zip(path,path[1:]))
                for key,(pairs,removed) in models.items():
                    translated=[edge for edge in path if edge not in removed]
                    count=totals[key]
                    count['cars']+=1
                    count['changed_cars']+=translated!=path
                    invalid=not translated or path[0] in removed or path[-1] in removed or any(p not in pairs for p in zip(translated,translated[1:]))
                    count['untranslatable']+=invalid
                    if invalid and len(examples[key])<5:
                        examples[key].append(car.get('id'))
            for key,count in totals.items():
                translations.append(dict(family=family,morning=day,site=key[0],drawing=key[1],
                                         status='VERIFIED edge-route translation; lane-path and signal checks are separate',
                                         baseline_invalid_routes=baseline_bad,route_sha256=route_hash,**dict(count),examples=examples[key]))
            print('VERIFIED translation',family,day,cars,'routes; baseline invalid',baseline_bad,flush=True)
    dump(out/'loads.json',dict(status='VERIFIED zero-step SOFTWARE TEST loads; inherited warnings retained',runs=loads))
    dump(out/'translations.json',dict(status='VERIFIED SOFTWARE TEST route audit; no rerouting or trip deletion',rows=translations))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    args=parser.parse_args()
    audit(args.data,HERE/'evidence',HERE/'.work')
