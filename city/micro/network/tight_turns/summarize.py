"""Summarize saved runs only; never infer street traffic from this experiment."""
import collections
import csv
import json
import statistics

from inventory import HERE, NET, ROUTES, digest, write_csv


def build():
    records = json.loads((HERE/'laboratories.json').read_text())
    audit = {(r['case'],r['variant']):r['increased_independent_intrusions']
             for r in json.loads((HERE/'waiting_audit.json').read_text())}
    grouped = collections.defaultdict(list)
    all_runs = []
    for path in sorted((HERE/'runs').glob('*.json')):
        r = json.loads(path.read_text())
        all_runs.append(r)
        grouped[(r['case'],r['mode'],r['control'])].append(r)
    rows = []
    for (case,mode,control),runs in sorted(grouped.items()):
        clear = [r['clearance_s'] for r in runs if r['clearance_s'] is not None]
        scheduled = sum(r['scheduled'] for r in runs)
        info = records[case]['variants'][mode]
        rows.append(dict(case=case,junction=records[case]['row']['junction'],variant=mode,control=control,
                         through_relation=records[case]['through_relation'],
                         runs=len(runs),complete_grid=len(runs)==60 and
                         {(r['gap_s'],r['seed']) for r in runs} == {(g,s) for g in (2,4,8) for s in range(61001,61021)},
                         variant_status=info['status'],
                         collision_runs=sum(r['collision_count']>0 for r in runs),
                         collision_events=sum(r['collision_count'] for r in runs),
                         stopped_intrusion_runs=sum(r['stopped_intrusion_frames']>0 for r in runs),
                         max_stopped_intrusion_area_m2=max(r['max_stopped_intrusion_area_m2'] for r in runs),
                         body_overlap_runs=sum(r['overlap_frames']>0 for r in runs),
                         stopped_overlap_runs=sum(r['stopped_overlap_frames']>0 for r in runs),
                         overlaps_without_sumo_collision_runs=sum(r['overlap_frames']>0 and r['collision_count']==0 for r in runs),
                         unfinished_runs=sum(r['finished']!=r['scheduled'] for r in runs),
                         unfinished_cars=sum(r['scheduled']-r['finished'] for r in runs),
                         scheduled_cars=scheduled,entered_cars=sum(r['entered'] for r in runs),
                         waiting_to_enter_cars=sum(r['waiting_to_enter'] for r in runs),
                         departDelay_mean_s=round(sum(r['departDelay_sum_s'] for r in runs)/scheduled,6),
                         timeLoss_mean_s=round(sum(r['timeLoss_sum_s'] for r in runs)/scheduled,6),
                         clear_observations=len(clear),clear_min_s=min(clear) if clear else 'UNKNOWN',
                         clear_median_s=statistics.median(clear) if clear else 'UNKNOWN',
                         clear_max_s=max(clear) if clear else 'UNKNOWN',
                         passing_runs=sum(r['pass'] for r in runs),
                         other_path_intrusion_increases=audit.get((case,mode),0),
                         all_safety_gates=len(runs)==60 and all(r['pass'] for r in runs)
                                          and (control or audit.get((case,mode),0)==0),
                         status='SOFTWARE TEST; VERIFIED saved outputs; ASSUMED laboratory demand'))
    write_csv(HERE/'results.csv',rows)
    gaps = []
    for (case,mode,control),runs in sorted(grouped.items()):
        if control:
            continue
        for gap in (2,4,8):
            group = [r for r in runs if r['gap_s']==gap]
            scheduled = sum(r['scheduled'] for r in group)
            gaps.append(dict(case=case,junction=records[case]['row']['junction'],variant=mode,gap_s=gap,
                             runs=len(group),collisions=sum(r['collision_count'] for r in group),
                             departDelay_mean_s=round(sum(r['departDelay_sum_s'] for r in group)/scheduled,6),
                             timeLoss_mean_s=round(sum(r['timeLoss_sum_s'] for r in group)/scheduled,6),
                             stopped_intrusion_runs=sum(r['stopped_intrusion_frames']>0 for r in group),
                             stopped_overlap_runs=sum(r['stopped_overlap_frames']>0 for r in group),
                             body_overlap_runs=sum(r['overlap_frames']>0 for r in group),
                             unfinished_runs=sum(r['finished']!=r['scheduled'] for r in group),
                             status='SOFTWARE TEST; VERIFIED saved outputs; ASSUMED laboratory demand'))
    with open(HERE/'gap_results.csv','w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(gaps[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(gaps)
    original = json.loads((HERE/'inventory_summary.json').read_text())
    controls = [r for r in all_runs if r['control']]
    turns = [r for r in all_runs if not r['control']]
    summary = dict(status='SOFTWARE TEST; VERIFIED saved laboratory outputs, no city inference',
                   runs=len(all_runs),expected_runs=21*3*3*20*2,
                   complete_grid=len(rows)==126 and all(r['complete_grid'] for r in rows),
                   control_runs=len(controls),failed_control_runs=sum(not r['pass'] for r in controls),
                   control_collisions=sum(r['collision_count'] for r in controls),
                   turn_runs=len(turns),turn_collisions=sum(r['collision_count'] for r in turns),
                   all_gate_rows=sum(r['all_safety_gates'] for r in rows if not r['control']),
                   independent_all_gate_rows=sum(r['all_safety_gates'] for r in rows if not r['control'] and r['case']!=17),
                   following_only_case=17,
                   changed_repair_gate_rows=[dict(case=r['case'],variant=r['variant']) for r in rows
                                            if r['all_safety_gates'] and not r['control']
                                            and r['variant']!='base' and r['variant_status'].startswith('ASSUMED')],
                   min_memory_mb=min(r['available_memory_mb'] for r in all_runs),
                   max_run_wall_s=max(r['wall_s'] for r in all_runs),
                   end_range_s=[min(r['end_s'] for r in all_runs),max(r['end_s'] for r in all_runs)],
                   source_net_unchanged=digest(NET)==original['net_sha256'],
                   source_routes_unchanged=digest(ROUTES)==original['routes_sha256'])
    (HERE/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))
    print('Named case:')
    for r in rows:
        if r['case']==20 and not r['control']:
            print(json.dumps(r))


if __name__ == '__main__':
    build()
