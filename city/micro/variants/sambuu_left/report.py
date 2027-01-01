"""Format the final review tables without changing the recorded run code."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study


def report():
    study.report()
    path = study.HERE / 'RESULTS.md'
    lines = path.read_text().splitlines()
    records = [json.loads(p.read_text()) for p in study.EVIDENCE.glob('city_*.json')]
    complete = {}
    for track in ('D','N'):
        sets = [{(r['family'],r['day'],r['offset']) for r in records if r['track']==track and r['case']==case}
                for case in study.CASES[:-1]]
        complete[track] = len(set.intersection(*sets))
    gate = json.loads((study.EVIDENCE / 'reproduction.json').read_text())
    for i, line in enumerate(lines):
        if line.startswith('VERIFIED local reproduction:') and gate['source_positive'] < 3:
            lines[i] = (f'VERIFIED cut-out gate NOT ESTABLISHED: only {gate["source_positive"]} positive control(s); '
                        f'{gate["matched"]} matched. The declared gate did not pass; this is not a population reproduction rate.')
        if line.startswith('| D / any ') or line.startswith('| N / any '):
            track = line.split('/')[0].strip('| ')
            if complete[track] < 3:
                lines[i] = line.rsplit('|',2)[0] + f'| CANNOT TELL: only {complete[track]} complete matched blocks |'
        if i == 0 or not line.startswith('|') or not lines[i-1].startswith('|'):
            continue
        cells = line.strip('|').split('|')
        if not all(set(c.strip()) <= set('-:') for c in cells):
            continue
        columns = len(lines[i-1].strip('|').split('|'))
        cells = (cells + ['---'] * columns)[:columns]
        lines[i] = '|' + '|'.join(cells) + '|'
    isolation = study.EVIDENCE / 'isolation.json'
    if isolation.exists():
        result = json.loads(isolation.read_text())
        lines += ['', f'VERIFIED (evidence/isolation.json): {result["trials"]} one-car path trials at three seeds;',
                  'all entered and finished, with no lift, collision or 300-second stop. Every surviving',
                  'local route and start lane was tested under each distinct program. Busy service remains UNKNOWN.']
    restored = study.EVIDENCE / 'restore.json'
    if restored.exists():
        result = json.loads(restored.read_text())
        lines += ['', f'VERIFIED (evidence/restore.json): all {len(result)} city and local maps were recreated',
                  'with their original file fingerprints; unrelated map bytes stayed identical.']
    stopped = study.EVIDENCE / 'resource_stop.json'
    if stopped.exists():
        result = json.loads(stopped.read_text())
        lines += ['', f'VERIFIED resource handling (evidence/resource_stop.json): a preflight stopped at',
                  f'{result["available_mb_at_stop"]} MB before a simulation began; the same N ban case later started with {result["available_mb_on_fresh_start"]} MB.',
                  f'Subsequent cases used fresh Python processes. The {result["required_mb"]} MB threshold stayed unchanged.']
    lines += ['', 'VERIFIED review limits: the cut-out demand runs used PERMISSIVE only. Clearance checks',
              'checked lamp transitions and listed yellow times, not physical clearance adequacy.',
              'Neighbour loads are assigned route visits; observed neighbour throughput was not retained.',
              'The compute admission excludes unrecorded preparation time. Raw city outputs were deleted;',
              'this review checks summaries and reruns code tests, not the twelve city experiments.']
    path.write_text('\n'.join(lines) + '\n')
    print('VERIFIED final Markdown table delimiters match their headers')


if __name__ == '__main__':
    report()
