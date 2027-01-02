"""VERIFIED exact from-lane/to-lane path coverage, supplementing isolation."""
import csv
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from common import EVIDENCE, HERE, WORK, digest, save
from runtime import run


def main():
    records={}
    for descriptor_path in sorted(EVIDENCE.glob('*_patch.json')):
        descriptor=json.loads(descriptor_path.read_text())
        if 'geometry' not in descriptor:
            continue
        site=descriptor['site']
        g=descriptor['geometry']
        for kind in ('none','rule','alternative'):
            if kind!='none' and not descriptor.get(kind,{}).get('passed'):
                continue
            net=EVIDENCE/(site['report']+'.net.xml.gz') if kind=='none' else WORK/(site['id']+'_'+kind+'.net.xml.gz')
            key=site['id']+'_'+kind
            folder=WORK/'exact_paths'
            folder.mkdir(exist_ok=True)
            schedule=folder/'paths.txt'
            schedule.write_text(''.join(f'm{t["index"]} {t["fromLane"]} {t["toLane"]} {t["via"]} {t["from"]} {t["to"]}\n' for t in g['turns']))
            fp=dict(net=digest(net,True),schedule=digest(schedule),probe=digest(WORK/'paths'),code=digest(Path(__file__)),
                    source=digest(HERE/'paths.cpp'),runtime=digest(HERE/'runtime.py'),common=digest(HERE/'common.py'))
            out=WORK/'path_results'/(key+'.json')
            if out.exists():
                record=json.loads(out.read_text())
                if record['fingerprint']!=fp:
                    raise ValueError('Stale exact path coverage')
            else:
                execution=run([WORK/'paths',net,schedule,folder,'42'],folder,key+'_exact_paths')
                rows=list(csv.DictReader((folder/'paths.csv').open())) if execution['returncode']==0 else []
                trips={t.get('id'):t for t in ET.parse(folder/'tripinfo.xml').getroot().findall('tripinfo')} if rows else {}
                passed=len(rows)==len(g['turns'])
                for row in rows:
                    t=g['turns'][int(row['id'][1:])]
                    trip=trips.get(row['id'])
                    correct=(trip is not None and trip.get('departLane')==t['from']+'_'+t['fromLane'] and
                             trip.get('arrivalLane')==t['to']+'_'+t['toLane'] and row['chosen_via']==t['via'] and
                             row['chosen_to']==t['to']+'_'+t['toLane'] and row['finished']=='1' and
                             row['lifts']==row['collisions']=='0' and float(row['longest_stop_s'])<300)
                    row['passed']=correct
                    row['waiting_to_enter_departDelay_s']=float(trip.get('departDelay')) if trip is not None else None
                    row['delay_on_road_timeLoss_s']=float(trip.get('timeLoss')) if trip is not None else None
                    passed &= correct
                record=dict(status='VERIFIED SOFTWARE TEST; exact lane path supplement',passed=bool(passed),
                            fingerprint=fp,execution=execution,paths=rows,step_s=0.1,
                            configuration='ASSUMED isolation only: fixed arrival lane at position 0.1 m; autonomous lane changes off')
                save(out,record)
            records[key]=record
            print(key,'exact paths','PASS' if record['passed'] else 'FAIL',len(record['paths']),flush=True)
            save(EVIDENCE/'exact_paths.json',records)


if __name__=='__main__':
    main()
