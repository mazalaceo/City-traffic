"""VERIFIED fault-only comparisons, compact evidence and provisional admission."""
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
from common import EVIDENCE, WORK, digest, elements, save
from demand import FAMILIES
from measure import schedule
from bounds import road_upper


def write_table(path, rows):
    if not rows:
        return
    with gzip.open(path, 'wt', newline='') as stream:
        writer = csv.DictWriter(stream, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def collision_streams(result, net, cars):
    ends = {e.get('id'): (e.get('from'), e.get('to')) for e in elements(net)
            if e.tag == 'edge' and e.get('function') is None}
    def stream(name, lane):
        edges = cars[name]['edges']
        if lane.startswith(':'):
            node = lane[1:].rsplit('_', 2)[0]
            matches = sorted({a + '>' + b for a, b in zip(edges, edges[1:]) if ends[a][1] == node})
        else:
            edge = lane.rsplit('_', 1)[0]
            matches = sorted({a + '>' + b for a, b in zip(edges, edges[1:]) if a == edge or b == edge})
            if len(edges) == 1 and edges[0] == edge:
                matches = [edge + '>END']
        return matches[0] if len(matches) == 1 else 'UNKNOWN[' + ','.join(matches) + ']'
    keys = Counter()
    for event in result['collisions']:
        lane = event['lane']
        key = event['type'] + ':' + '|'.join(sorted(stream(event[name], lane) for name in ('collider', 'victim')))
        keys[key] += 1
    return dict(keys)


def compare(base, altered, site, descriptor, cars):
    # All cases use exactly the same scheduled visits, options, seed and recorder.
    if base['fingerprint']['routes'] != altered['fingerprint']['routes'] or base['fingerprint']['options'] != altered['fingerprint']['options']:
        raise ValueError('Unmatched demand or behaviour')
    if base['fingerprint']['code'] != altered['fingerprint']['code']:
        raise ValueError('Unmatched recorder')
    net = EVIDENCE / (site['report'] + '.net.xml.gz')
    bcollision = collision_streams(base, net, cars)
    acollision = collision_streams(altered, net, cars)
    baseline_unknown = any('UNKNOWN' in k for k in bcollision)
    new_collisions = sorted(k for k in set(acollision) - set(bcollision) if 'UNKNOWN' not in k) if not baseline_unknown else []
    new_overlaps = sorted(set(altered['overlaps']['recorded']) - set(base['overlaps']['recorded']))
    def nonclip(result):
        return {key for key, value in result['overlaps']['recorded'].items()
                if value['pairs'] > value.get('clips', 0)}
    new_nonclip = sorted(nonclip(altered) - nonclip(base))
    unserved = []
    incoming = set(descriptor['geometry']['incoming_lanes'])
    for movement, baseline_count in base['probe']['service'].items():
        if movement.split('>')[0] not in incoming:
            continue
        if baseline_count and not altered['probe']['service'].get(movement, 0) and altered['probe']['queued_seconds'].get(movement, 0):
            unserved.append(movement)
    unknown = baseline_unknown or any('UNKNOWN' in k for k in acollision)
    fault = bool(new_collisions or new_overlaps or new_nonclip or unserved)
    return dict(passed=not (fault or unknown), fault=fault,
                new_collision_streams=new_collisions, new_recorded_overlap_streams=new_overlaps,
                new_nonclip_overlap_streams=new_nonclip,
                never_discharged=unserved, collision_context_unknown=unknown,
                baseline_collision_streams=bcollision, altered_collision_streams=acollision,
                new_swept_only_streams=sorted(set(altered['overlaps']['swept_only']) - set(base['overlaps']['swept_only'])),
                note='Fault-only screen. New recorded clips also withhold admission conservatively; delay never rejects.')


def main():
    sites = json.loads((EVIDENCE / 'sites.json').read_text())
    exact_path = EVIDENCE / 'exact_paths.json'
    exact = json.loads(exact_path.read_text()) if exact_path.exists() else {}
    metrics_rows, queue_rows, comparison_rows, exposure_rows, details = [], [], [], [], {}
    results = {}
    schedules = {}
    failures = {}
    for path in sorted((WORK / 'runs').glob('*.json')):
        if path.name.endswith('.failed.json'):
            continue
        r = json.loads(path.read_text())
        results[r['key']] = r
        m, p = r['metrics'], r['probe']
        schedule_key = (r['report'], r['family'])
        if schedule_key not in schedules:
            schedules[schedule_key] = schedule(WORK / 'demand' / (r['report'] + '_' + r['family'] + '.rou.xml'))
        horizon_upper = road_upper(r, schedules[schedule_key])
        metrics_rows.append(dict(key=r['key'], report=r['report'], site=r['site'], family=r['family'], seed=r['seed'],
            case=r['case'], scheduled=m['scheduled'], entered=m.get('entered', 0), finished=m.get('finished', 0),
            never_entered=m.get('never_entered', 0), unfinished_on_road=m.get('unfinished_on_road', 0),
            waiting_to_enter_departDelay_mean_s=m['waiting_to_enter_mean_per_scheduled_s'],
            delay_on_road_timeLoss_mean_s=m['delay_on_road_mean_per_scheduled_s'],
            waiting_to_enter_departDelay_sum_s=m['waiting_to_enter_departDelay_s_sum'],
            delay_on_road_timeLoss_sum_s=m['delay_on_road_timeLoss_s_sum'],
            eventual_upper='UNKNOWN' if m['eventual_delay_upper_s'] is None else m['eventual_delay_upper_s'],
            within_horizon_road_upper_s=horizon_upper,
            collisions=len(r['collisions']), recorded_overlap_streams=len(r['overlaps']['recorded']),
            swept_only_streams=len(r['overlaps']['swept_only']), lifts=len(p['lifts']),
            standing_over300=len({v for ids in p['standing_by_lane'].values() for v in ids}),
            standing_original_cars_over300=len({v.rsplit('__',1)[0] for ids in p['standing_by_lane'].values() for v in ids}),
            execution_s=r['execution']['elapsed_s'], measurement_s=r['measurement_seconds'],
            status='VERIFIED SOFTWARE TEST; no exam passed'))
        for approach, q in p['queues'].items():
            lanes = [l for l in p['max_stop_by_lane'] if l.rsplit('_', 1)[0] == approach]
            standing = {v for l in lanes for v in p['standing_by_lane'].get(l, [])}
            queue_rows.append(dict(key=r['key'], approach=approach, max_queue_cars=q['max'],
                mean_queue_cars=round(q['sum']/p['samples'], 5), standing_over300_cars=len(standing),
                standing_over300_original_cars=len({v.rsplit('__',1)[0] for v in standing}),
                longest_continuous_stop_s=max((p['max_stop_by_lane'][l] for l in lanes), default=0)))
    all_complete = True
    for site in sites:
        sid = site['id']
        descriptor = json.loads((EVIDENCE / (sid + '_patch.json')).read_text())
        gates_path = EVIDENCE / (sid + '_gates.json')
        gates = json.loads(gates_path.read_text())['cases'] if gates_path.exists() else {}
        exposure = {}
        movement_pairs = {(t['from'],t['to']) for t in descriptor.get('geometry',{}).get('turns',[])}
        for family in FAMILIES:
            skey = (site['report'],family)
            if skey not in schedules:
                schedules[skey] = schedule(WORK/'demand'/(site['report']+'_'+family+'.rou.xml'))
            nvisits = occurrences = 0
            for car in schedules[skey].values():
                n = sum((a,b) in movement_pairs for a,b in zip(car['edges'],car['edges'][1:]))
                nvisits += n > 0
                occurrences += n
            exposure[family] = nvisits
            exposure_rows.append(dict(site=sid,family=family,scheduled_cut_visits=len(schedules[skey]),
                                     scheduled_crossing_visits=nvisits,movement_occurrences=occurrences,
                                     status='VERIFIED planned route visits; actual arrival/discharge measured separately'))
        verdict = dict(status='PROVISIONAL', place=site['certainty'], timing='UNKNOWN',
                       location_admissible=site['location_admissible'], admitted=False, cases={},
                       scheduled_crossing_visits_by_family=exposure,
                       mapped_left_or_uturn_movements=sum(t.get('dir') in ('l','L','t') for t in descriptor.get('geometry',{}).get('turns',[])),
                       alternative_same_phases_as_rule=bool(descriptor.get('rule',{}).get('passed') and
                           descriptor.get('alternative',{}).get('passed') and
                           descriptor['rule']['patch']['programme']['phases'] == descriptor['alternative']['patch']['programme']['phases']))
        for kind in ('rule', 'alternative'):
            if not descriptor.get(kind, {}).get('passed'):
                reason = descriptor.get(kind, {}).get('reason', descriptor.get('reason', 'Structural construction failed'))
                verdict['cases'][kind] = dict(status='REJECTED structural gate', reason=reason,
                                              complete=True, pairs=0, failed_pairs=0)
                continue
            if kind not in gates:
                verdict['cases'][kind] = dict(status='INCOMPLETE isolated gate', complete=False, pairs=0, failed_pairs=0)
                all_complete = False
                continue
            if not gates[kind]['passed']:
                verdict['cases'][kind] = dict(status='REJECTED isolated gate', complete=True, pairs=0, failed_pairs=0)
                continue
            if not all(exact.get(sid+'_'+c,{}).get('passed') for c in ('none',kind)):
                verdict['cases'][kind] = dict(status='INCOMPLETE exact lane coverage',complete=False,pairs=0,failed_pairs=0)
                all_complete = False
                continue
            complete, failed_pairs, pairs, unknown_pairs = True, 0, 0, 0
            for family in FAMILIES:
                cars = schedule(WORK / 'demand' / (site['report'] + '_' + family + '.rou.xml'))
                for k in range(5):
                    base_key = f'{site["report"]}_{family}_k{k}_none'
                    case_key = f'{sid}_{family}_k{k}_{kind}'
                    b, a = results.get(base_key), results.get(case_key)
                    row = dict(site=sid, family=family, seed_offset=k, case=kind, status='MISSING',
                               scheduled_crossing_visits=exposure[family],
                               new_collision_streams='', new_recorded_overlap_streams='', never_discharged='')
                    if a and b:
                        c = compare(b, a, site, descriptor, cars)
                        pairs += 1
                        failed_pairs += c['fault']
                        unknown_pairs += c['collision_context_unknown']
                        row.update(status=('NULL no crossing visits' if exposure[family] == 0 else 'PASS SOFTWARE TEST') if c['passed'] else 'REJECT fault' if c['fault'] else 'INCONCLUSIVE collision context',
                                   new_collision_streams=len(c['new_collision_streams']),
                                   new_recorded_overlap_streams=len(c['new_recorded_overlap_streams']),
                                   never_discharged=len(c['never_discharged']))
                        if not c['passed']:
                            failures[case_key] = c
                    else:
                        complete = False
                    comparison_rows.append(row)
            verdict['cases'][kind] = dict(status='REJECTED faults' if failed_pairs else 'INCONCLUSIVE collision context' if unknown_pairs else 'PASS SOFTWARE TEST' if complete else 'INCOMPLETE',
                                         pairs=pairs, failed_pairs=failed_pairs, unknown_pairs=unknown_pairs, complete=complete)
            all_complete &= complete
        verdict['admitted'] = (site['location_admissible'] and
                               all(c['status'] == 'PASS SOFTWARE TEST' for c in verdict['cases'].values()))
        details[sid] = verdict
    write_table(EVIDENCE / 'runs.csv.gz', metrics_rows)
    write_table(EVIDENCE / 'queues.csv.gz', queue_rows)
    write_table(EVIDENCE / 'comparisons.csv.gz', comparison_rows)
    write_table(EVIDENCE / 'exposure.csv.gz', exposure_rows)
    with gzip.open(EVIDENCE / 'faults.json.gz', 'wt') as stream:
        json.dump(failures, stream, ensure_ascii=False, separators=(',', ':'))
    manifest = dict(status='VERIFIED SOFTWARE TEST; no exam passed', local_matrix_complete=all_complete,
                    completed_unique_runs=len(results), sites=details,
                    postprocessing_code={'analyse.py':digest(Path(__file__)), 'bounds.py':digest(Path(__file__).with_name('bounds.py'))},
                    admitted=[sid for sid, d in details.items() if d['admitted']],
                    evidence_hashes={name: digest(EVIDENCE / name) for name in ('runs.csv.gz', 'queues.csv.gz',
                                                                              'comparisons.csv.gz', 'faults.json.gz', 'exposure.csv.gz')})
    save(EVIDENCE / 'admission.json', manifest)
    print('Local matrix', 'COMPLETE' if all_complete else 'INCOMPLETE', len(results), 'unique runs')
    for sid, d in details.items():
        print(sid, 'ADMITTED' if d['admitted'] else 'WITHHELD', d['place'],
              {k: (v['status'], v['pairs'], v['failed_pairs']) for k, v in d['cases'].items()})


if __name__ == '__main__':
    main()
