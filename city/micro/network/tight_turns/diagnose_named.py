"""Compare independent body measurements with the detector's event snapshots."""
import collections
import csv
import json

from inventory import HERE, write_csv


def build():
    summary = {}
    for mode in ('base','move','before'):
        rows = [json.loads(p.read_text()) for p in sorted((HERE/'runs').glob(f'20_{mode}_*turn.json'))]
        event_states = collections.Counter()
        for r in rows:
            for snapshot in r['collision_snapshots']:
                turn = next(v for v in snapshot['cars'] if v['id']=='turn')
                event_states[(turn['lane'],float(turn['speed'])<0.1)] += 1
        summary[mode] = dict(runs=len(rows),collision_events=sum(r['collision_count'] for r in rows),
                             stopped_overlap_runs=sum(r['stopped_overlap_frames']>0 for r in rows),
                             overlap_without_detector_runs=sum(r['overlap_frames']>0 and not r['collision_count'] for r in rows),
                             collision_event_states=[dict(lane=lane,stopped=stopped,count=n)
                                                     for (lane,stopped),n in sorted(event_states.items())],
                             by_gap={str(g):dict(runs=sum(r['gap_s']==g for r in rows),
                                         collision_events=sum(r['collision_count'] for r in rows if r['gap_s']==g),
                                         stopped_overlap_runs=sum(r['stopped_overlap_frames']>0 for r in rows if r['gap_s']==g))
                                     for g in (2,4,8)})
    geometry = json.loads((HERE/'inventory_summary.json').read_text())['named']
    out = dict(status='SOFTWARE TEST; VERIFIED FCD and collision snapshots',geometry=geometry,variants=summary,
               interpretation='Mutual foe/yield entries exist. Unsafe standing footprint and later moving-body conflicts are distinct observations. Earlier waiting does not fix moving collisions. Exact internal gap-acceptance implementation is UNKNOWN; no source-level engine trace was run.')
    (HERE/'named_diagnosis.json').write_text(json.dumps(out,indent=2)+'\n')
    with open(HERE/'inventory.csv') as f:
        rows = [dict(r,collision_mechanism='UNKNOWN unless sampled; waiting exposures in main_street_exposures.csv',
                     street_permission='UNKNOWN') for r in csv.DictReader(f) if r['kind']=='b' and r['main_road']=='True']
    rows.sort(key=lambda r:(-int(r['edge_pair_uses']),r['junction'],r['from_edge'],r['to_edge']))
    write_csv(HERE/'main_street_tight_candidates.csv',rows)
    print(json.dumps(summary,indent=2))
    print('Main-road tight-turn candidates:',len(rows))


if __name__ == '__main__':
    build()
