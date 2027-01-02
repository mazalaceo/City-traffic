"""Write plain VERIFIED SOFTWARE TEST results from the kept compressed tables."""
from collections import defaultdict
import csv
import gzip
import json
from common import HERE, EVIDENCE


def span(rows,field):
    values=[float(r[field]) for r in rows]
    return f'{min(values):.2f}–{max(values):.2f}' if values else 'MISSING'


def main():
    admission=json.loads((EVIDENCE/'admission.json').read_text())
    with gzip.open(EVIDENCE/'runs.csv.gz','rt') as stream:
        rows=list(csv.DictReader(stream))
    grouped=defaultdict(list)
    for row in rows:
        grouped[row['site'],row['case'],row['family']].append(row)
    lines=['# Results of the provisional-light SOFTWARE TESTS','',
           'VERIFIED (evidence/runs.csv.gz, comparisons.csv.gz and admission.json):',
           f'{admission["completed_unique_runs"]} completed local runs; matrix '+
           ('COMPLETE.' if admission['local_matrix_complete'] else 'INCOMPLETE.'),'',
           'No simulation has passed an exam. These are not measured city traffic.',
           'Each family uses its learned day 20 and five SUMO seeds; these are not',
           'independent mornings. N (building ends) is experimental; D (main-road',
           'ends) is the development reference (VERIFIED ../../DECISIONS.md).','',
           'All timing is ASSUMED and remains UNKNOWN on the street. Locations are',
           'MAPPED candidates for REPORTED lights, not street observations. Delay',
           'does not reject a light. The safety comparison records new collision',
           'streams, recorded overlap streams and queued movements with no discharge.',
           'Unknown collision context is INCONCLUSIVE. R28/R40 also require local',
           'place confirmation, regardless of any software outcome.','',
           '| Candidate | Rule | Alternative | Place | Handover |',
           '|---|---|---|---|---|']
    for sid,verdict in admission['sites'].items():
        cells=[]
        for kind in ('rule','alternative'):
            c=verdict['cases'][kind]
            cells.append(f'{c["status"]}; {c["failed_pairs"]}/{c["pairs"]} fault pairs'+
                         ('; same phases as rule' if kind=='alternative' and verdict.get('alternative_same_phases_as_rule') else ''))
        lines.append(f'| {sid} | {cells[0]} | {cells[1]} | {verdict["place"]} | '+
                     ('ADMITTED' if verdict['admitted'] else 'WITHHELD')+' |')
    lines += ['', 'VERIFIED scheduled exposure (exposure.csv.gz): zero crossing visits are',
              'a null test for that site/family, not evidence of safety or improvement.',
              'The surrounding cut-out still runs with every scheduled local visit.','',
              '| Candidate | Family | Cut-out visits | Crossing visits |',
              '|---|---|---:|---:|']
    with gzip.open(EVIDENCE/'exposure.csv.gz','rt') as stream:
        for row in csv.DictReader(stream):
            lines.append(f'| {row["site"]} | {row["family"]} | {row["scheduled_cut_visits"]} | {row["scheduled_crossing_visits"]} |')
    lines += ['', 'The ranges below are the minimum–maximum across the five fixed seeds,',
              'not confidence intervals. Both delays are per scheduled cut-out visit.',
              'Unfinished visits give observed lower bounds; eventual delay is UNKNOWN.',
              'Waiting outside is included, never discarded. These entrances and open',
              'boundaries do not reproduce city feedback. Compare rows only within the',
              'same report/family/seed and use the raw paired table for faults.','',
              '| Candidate / no-light area | Case | Family | Runs | Waiting to enter (departDelay), s | Delay on road (timeLoss), s | Visits standing >=300 s | Collisions |',
              '|---|---|---|---:|---:|---:|---:|---:|']
    for (sid,case,family),group in sorted(grouped.items()):
        lines.append(f'| {sid} | {case} | {family} | {len(group)} | '+
                     span(group,'waiting_to_enter_departDelay_mean_s')+' | '+
                     span(group,'delay_on_road_timeLoss_mean_s')+' | '+
                     span(group,'standing_over300')+' | '+span(group,'collisions')+' |')
    lines += ['', 'VERIFIED: queues.csv.gz retains every monitored approach, including zero',
              'queues, maximum and mean queued cars, longest stop and distinct long-stop',
              'cars. The raw compact records in work/runs also retain lane locations,',
              'lift lanes, per-movement service, input/code fingerprints and censoring.',
              'The separate faults file names each new stream pair, not just totals.','',
              'VERIFIED (city_checks.json when present): at most four city pairs are',
              'permitted, solely to check breakage. They cannot show better or worse.',
              'If no light is admitted, zero city demand runs are performed. Full demand,',
              'a street exam, current operation and real programmes remain untested.','']
    (HERE/'RESULTS.md').write_text('\n'.join(lines))
    print('Wrote RESULTS.md with',len(grouped),'family/case ranges; no delay-based admission.')


if __name__=='__main__':
    main()
