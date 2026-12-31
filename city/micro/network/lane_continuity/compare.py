"""Apply PLAN.md without rounding counts or pooling identities across seeds."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import shutil

from classify import table
from patches import evidence
from simulate import CHANGES, SEEDS


def loss(before, after):
    if len(before) != 3 or len(after) != 3:
        raise ValueError('Need all three seeds')
    return 10 * sum(after) < 9 * sum(before)


def difference(before, after):
    return sorted(set(map(tuple, after)) - set(map(tuple, before)))


def distinct_locks(locks):
    """Both gridlock and stuck can report the same waiting ring."""
    rings = {tuple(sorted(g[1:])) for g in locks if g[0] == 'ring'}
    return [g for g in locks if not (
        g[:2] == ['stuck', 'ring'] and tuple(sorted(g[3:])) in rings)]


def flows(site, before, after, targets):
    demand = before['scheduled'].copy()
    if demand != after['scheduled']:
        raise ValueError('Different scheduled movements')
    for roads in targets:
        demand.setdefault(roads, 0)
    rows = []
    for key, n in sorted(demand.items()):
        old, new = [[s['through'].get(key, 0) for s in result['seeds']] for result in (before, after)]
        if max(old + new) > n:
            raise ValueError('Too many cars through')
        rows.append(dict(site=site, roads=key, rank=targets.get(key, ''), scheduled=n,
                         b42=old[0], b43=old[1], b44=old[2], a42=new[0], a43=new[1], a44=new[2],
                         before_mean=round(sum(old)/3, 2), after_mean=round(sum(new)/3, 2),
                         loss_over_10=loss(old, new)))
    return rows


def checks(site, side, run):
    for seed, data in zip(SEEDS, run['seeds'], strict=True):
        yield dict(site=site, side=side, seed=seed, **data['status'], signals=run['signals'],
                   blocked_three_seeds=run['service']['status'], locks=len(data['locks']),
                   pairs=len(data['pairs']), estimated_only=len(data['guesses']), delayed=data['delayed'],
                   **{k: v for k, v in data['accounting'].items() if k != 'teleport_reasons'})


def by_seed(before, after, key):
    return [(s, item) for s, b, a in zip(SEEDS, before['seeds'], after['seeds'], strict=True)
            for item in difference(b[key], a[key])]


def verdict(site, before, after, delta, targets, counts):
    needed = {r['roads'] for r in targets if r['rank'] <= 10 or r == targets[0]}
    listed = {r['roads'] for r in targets}
    if not listed <= before['forced'].keys():
        raise ValueError('Listed movement missing from baseline')
    residual = listed - set(delta['gone'])
    if residual != listed & after['forced'].keys():
        raise ValueError('Local and global movement checks disagree')
    remaining = needed & residual
    losses = [r['roads'] for r in counts if r['loss_over_10']]
    locks = by_seed(before, after, 'locks')
    pairs = by_seed(before, after, 'pairs')
    guesses = by_seed(before, after, 'guesses')
    orphan = sorted(set(before['receiving']) - set(after['receiving']))
    failures = []
    for found, name in [(remaining, 'target remains'), (losses, 'flow loss'),
                        (locks, 'new lock'), (pairs, 'new pair')]:
        if found:
            failures.append(name)
    decision = 'REJECT' if failures else 'PASS'
    for d in [before, after]:
        for run in d['seeds']:
            if run['status']['accounting'] != 'PASS' or d['signals'] != 'PASS':
                failures.append('invalid comparison')
                if decision == 'PASS':
                    decision = 'INCONCLUSIVE'
            if any(run['status'][k] == 'INCONCLUSIVE' for k in ('stuck cars', 'gridlock', 'overlaps')):
                if decision == 'PASS':
                    decision = 'INCONCLUSIVE'
    if delta['worse']:
        failures.append('forced elsewhere')
    if orphan:
        failures.append('lane loses feed')
    if after['service']['status'] == 'FAIL':
        failures.append('blocked turn')
    if any('FAIL' in s['status'].values() for s in after['seeds']):
        failures.append('failed check')
    uncertain = any(d['service']['status'] == 'INCONCLUSIVE'
                    or any('INCONCLUSIVE' in s['status'].values() or s['guesses'] for s in d['seeds'])
                    for d in (before, after))
    adoption = 'REJECT' if failures else 'HOLD' if uncertain or decision != 'PASS' else 'ACCEPT'
    outstanding = [r['rank'] for r in targets if r['roads'] in residual]
    details = dict(site=site, still_forced=outstanding, new_locks=locks, lost_feeds=orphan, losses=losses, **delta)
    row = dict(site=site, targets=' '.join(str(r['rank']) for r in targets if r['roads'] in needed),
               listed=len(listed), still_forced=len(outstanding), cleared=len(needed) - len(remaining),
               removed=len(delta['gone']), worse=len(delta['worse']),
               lost_feeds=len(orphan), losses=len(losses), new_locks=len(locks),
               new_pairs=len(pairs), new_estimates=len(guesses), rule=decision, adoption=adoption,
               reasons=', '.join(dict.fromkeys(failures)) or ('unresolved checks' if uncertain else ''))
    return row, details


def pair_rows(site, before, after):
    for seed, b, a in zip(SEEDS, before['seeds'], after['seeds'], strict=True):
        for key in ('pairs', 'guesses'):
            old = set(map(tuple, b[key]))
            new = set(map(tuple, a[key]))
            for pair in sorted(old | new):
                yield dict(site=site, seed=seed, kind=key, first=pair[0], second=pair[1],
                           before=pair in old, after=pair in new, added=pair not in old)


def check_inputs(directory, before, after):
    """Refuse stale summaries and mispaired seeds, even when totals match."""
    routes = sha256((directory / 'cars.rou.xml').read_bytes()).hexdigest()
    for side, data in [('before', before), ('after', after)]:
        net = sha256((directory / (side + '.net.xml')).read_bytes()).hexdigest()
        if data['route_hash'] != routes or data['net_hash'] != net:
            raise ValueError('Inputs changed since audit')
        if tuple(s['seed'] for s in data['seeds']) != SEEDS:
            raise ValueError('Wrong seeds or seed order')


def report(work, out):
    summary, counts, tests, blocked, details, log = [], [], [], [], [], []
    pairs, changes, warnings = [], [], []
    patch_dir = out / 'patches'
    patch_dir.mkdir(parents=True, exist_ok=True)
    for site in CHANGES:
        directory = work / str(site)
        def read(stem):
            return json.loads((directory / (stem + '.json')).read_text())
        before, after, targets = read('before'), read('after'), read('targets')
        check_inputs(directory, before, after)
        for seed in before['seeds'] + after['seeds']:
            seed['locks'] = distinct_locks(seed['locks'])
        changes.extend(evidence(site, directory))
        warnings.append(f'SOFTWARE TEST site {site} final conversion')
        warnings.extend((directory / 'conversion.log').read_text().splitlines())
        ranks = {r['roads']: r['rank'] for r in targets}
        rows = flows(site, before, after, ranks)
        for r in targets:
            if before['scheduled'].get(r['roads'], 0) != r['cars']:
                raise ValueError('Cut misses planned movement', r)
        row, detail = verdict(site, before, after, read('global'), targets, rows)
        pairs.extend(pair_rows(site, before, after))
        detail['locks'] = {}
        for side, run in [('before', before), ('after', after)]:
            tests.extend(checks(site, side, run))
            log.extend([f'SOFTWARE TEST site {site} {side}', *run['signal_log']])
            for seed, s in zip(SEEDS, run['seeds']):
                log.extend([f'Seed {seed}', *s['log']])
                detail['locks'][f'{side} {seed}'] = s['locks']
            log.extend(run['service']['lines'])
            for turn in run['service']['data']['turns']:
                blocked.append(dict(site=site, side=side, **{k: turn[k] for k in
                                    ('turn', 'scheduled', 'status', 'verdict', 'cars', 'floor', 'exit_blocked')}))
        summary.append(row)
        details.append(detail)
        counts.extend(rows)
        shutil.copyfile(directory / 'trial.con.xml', patch_dir / f'{site}.con.xml')
        print(site, row['rule'], row['adoption'], row['reasons'])
    for name, rows in [('decisions', summary), ('flows', counts), ('checks', tests), ('blocked', blocked)]:
        table(out / (name + '.csv'), rows)
    table(out / 'pairs.csv', pairs)
    table(out / 'links.csv', changes)
    (out / 'conversion.txt').write_text('\n'.join(warnings) + '\n')
    (out / 'details.json').write_text(json.dumps(details, indent=1) + '\n')
    (out / 'checks.txt').write_text('\n'.join(line.rstrip() for line in log) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    report(args.work, args.out)
