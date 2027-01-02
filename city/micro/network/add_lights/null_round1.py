"""Why round 1 is read as CANNOT TELL: its fault rule, applied to pairs of IDENTICAL maps with different random numbers.

Needs the 700 round-1 runs (not kept in the project): python3 null_round1.py FOLDER_WITH_RUNS WORK_FOLDER_WITH_DEMAND"""
import itertools
import json
import sys
from pathlib import Path

from analyse import compare
from common import EVIDENCE, save
from demand import FAMILIES
from measure import schedule


def failed(base, other, site, descriptor, cars):
    """Collision and overlap part of the round-1 rule. The discharge part is left out (its recorder had a fault)."""
    base, other = (dict(r, probe=dict(r['probe'], service={})) for r in (base, other))
    other['fingerprint'] = dict(other['fingerprint'], options=base['fingerprint']['options'])
    return compare(base, other, site, descriptor, cars)['fault']


def main(runs_folder, work):
    runs = {p.stem: json.loads(p.read_text()) for p in Path(runs_folder).glob('*.json') if '.failed' not in p.name}
    out = {}
    for site in json.loads((EVIDENCE / 'sites.json').read_text()):
        place, name = site['report'], site['id']
        descriptor = json.loads((EVIDENCE / (name + '_patch.json')).read_text())
        for family in FAMILIES:
            cars = schedule(Path(work) / 'demand' / f'{place}_{family}.rou.xml')
            none = [runs[f'{place}_{family}_k{k}_none'] for k in range(5)]
            if place + ' same map' not in out or len(out[place + ' same map']) < 20 * (FAMILIES.index(family) + 1):
                out.setdefault(place + ' same map', []).extend(
                    failed(a, b, site, descriptor, cars) for a, b in itertools.permutations(none, 2))
            for case in ('rule', 'alternative'):
                pairs = [(none[k], runs.get(f'{name}_{family}_k{k}_{case}')) for k in range(5)]
                out.setdefault(name + ' ' + case, []).extend(failed(a, b, site, descriptor, cars) for a, b in pairs if b)
    table = {k: dict(pairs=len(v), failed=sum(v), share=round(sum(v) / len(v), 3)) for k, v in sorted(out.items()) if v}
    save(EVIDENCE / 'null_round1.json', dict(status='SOFTWARE TEST; no exam passed', table=table))
    for k, v in table.items():
        print(k, v)


if __name__ == '__main__':
    main(*sys.argv[1:])
