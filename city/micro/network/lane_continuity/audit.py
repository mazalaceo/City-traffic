"""Run the project checks and save the identities needed for paired tests."""
import argparse
from collections import Counter
import gc
from hashlib import sha256
import json
from pathlib import Path

from simulate import SEEDS, CHANGES, runfiles
import run_checks
import overlaps
import shortlanes
from netfile import Net


def movements(roads):
    """Each turn and every longer contiguous chain in this visit."""
    for i in range(len(roads) - 1):
        for end in range(i + 2, len(roads) + 1):
            yield ' '.join(roads[i:end])


def entered(roads, times, last_lane, net):
    """Count an unfinished visit through its last reached normal road."""
    n = sum(t >= 0 for t in times)
    if (len(times) != len(roads) or any(t < 0 for t in times[:n])
            or times[:n] != sorted(times[:n])):
        raise ValueError('Incomplete or out-of-order exit times')
    if not last_lane:
        if n != len(roads):
            raise ValueError('Missing final position')
        return roads
    if n >= len(roads):
        raise ValueError('Finished route still on the road')
    if last_lane.startswith(':'):
        return roads[:n]  # still inside the junction
    if net.lanes[last_lane]['edge'] != roads[n]:
        raise ValueError((roads, times, last_lane))
    return roads[:n + 1]


def check_options(dest, path, routes):
    """A folder name alone is no evidence that the right seed ran."""
    expected = {'net-file': str(Path(path).resolve()), 'route-files': str(Path(routes).resolve()),
                'seed': dest.name, 'end': '3600', 'threads': '1', 'time-to-teleport': '-1',
                'collision.action': 'warn', 'collision.check-junctions': 'true',
                'vehroute-output.exit-times': 'true', 'vehroute-output.write-unfinished': 'true',
                'tripinfo-output.write-unfinished': 'true'}
    for name in ('vehroutes.xml', 'summary.xml', 'tripinfo.xml', 'collisions.xml', 'fcd.xml.gz'):
        used = runfiles.options_used(dest / name)
        for key, value in expected.items():
            if used.get(key) != value:
                raise ValueError(f'{dest} {name} unexpected {key}')


def through(dest, routes, net, account):
    trips = {}
    for car in runfiles.rows(dest / 'tripinfo.xml', 'tripinfo'):
        vid = car.get('id')
        depart = float(car.get('depart'))
        if vid in trips or depart - float(car.get('departDelay')) != routes[vid][0]:
            raise ValueError('Duplicate ID or different scheduled second', vid)
        trips[vid] = (depart, float(car.get('arrival')))
    if len(trips) != account['entered']:
        raise ValueError('Entered cars disagree with trip records')
    for t, last in runfiles.positions(dest):
        pass
    if set(last) != {v for v, (_, end) in trips.items() if end < 0}:
        raise ValueError('Final positions disagree with unfinished trips')
    if t != 3599:
        raise ValueError('Incomplete run')
    seen = set()
    counts = Counter()
    for el in runfiles.rows(dest / 'vehroutes.xml', 'vehicle'):
        vid = el.get('id')
        if vid in seen or vid not in trips or float(el.get('depart')) != trips[vid][0]:
            raise ValueError('Mismatched vehicle route', vid)
        seen.add(vid)
        route = el.find('route')
        roads = route.get('edges').split()
        if roads != routes[vid][1]:
            raise ValueError('Route changed')
        times = list(map(float, route.get('exitTimes').split()))
        reached = entered(roads, times, last[vid][4] if vid in last else None, net)
        counts.update(movements(reached))
    if seen != set(trips):
        raise ValueError('Missing vehicle route')
    delayed = sum(start > routes[v][0] for v, (start, _) in trips.items())
    return counts, delayed


def pair_ids(dest, files, net, data):
    pairs, guesses = set(), set()
    if data['overlaps'] or data['between_steps']:
        hits, between, info = overlaps.from_positions(dest, files, net)
        pairs.update(tuple(sorted(p)) for p in hits)
        guesses.update(tuple(sorted(p)) for p in between)
        for hit in runfiles.rows(dest / 'collisions.xml', 'collision'):
            pairs.add(tuple(sorted((hit.get('collider'), hit.get('victim')))))
    if len(pairs) != data['overlaps']:
        raise ValueError('Overlap count disagrees')
    return sorted(pairs), sorted(guesses)


def seed_checks(dest, net, files, routes):
    results = [
        run_checks.check_accounting(dest, files),
        run_checks.check_overlaps(dest, files, net),
        run_checks.check_gridlock(dest, net, files),
        run_checks.check_stuck(dest, net, files),
        run_checks.check_choke(dest, net, files),
    ]
    account, overlap, grid, stuck, choke = [r['data'] for r in results]
    pairs, guesses = pair_ids(dest, files, net, overlap)
    if account['scheduled'] != len(routes) or account['teleports']:
        raise ValueError(account)
    locks = [('stuck', g['kind'], g['lane'], *g['cars']) for g in stuck['groups']]
    locks.extend(('ring', *sorted(g['members'])) for g in grid['rings'])
    counts, delayed = through(dest, routes, net, account)
    return dict(status={r['check']: r['status'] for r in results},
                log=[line for r in results for line in r['lines']],
                accounting=account, pairs=pairs, guesses=guesses, locks=locks,
                through=counts, delayed=delayed, seed=int(dest.name))


def audit(directory, side):
    path = str(directory / (side + '.net.xml'))
    net = Net(path)
    files = [str(directory / 'cars.rou.xml')]
    routes = runfiles.routes(files)
    if len(routes) != sum(1 for _ in runfiles.rows(files[0], 'vehicle')):
        raise ValueError('Repeated vehicle ID')
    scheduled = Counter({' '.join(k): 0 for k in shortlanes.turns_of(net, set())})
    for _, roads in routes.values():
        scheduled.update(movements(roads))
    signals = run_checks.check_signals(net)
    forced = shortlanes.find(net, shortlanes.car_lanes(path))
    runs = [directory / side / str(s) for s in SEEDS]
    seeds = []
    for dest in runs:
        check_options(dest, path, files[0])
        seeds.append(seed_checks(dest, net, files, routes))
        print(directory.name, side, dest.name, *seeds[-1]['status'].values(), flush=True)
    controls = [directory / 'before' / str(s) for s in SEEDS] if side == 'after' else []
    service = run_checks.check_service(net, runs, files, controls, str(directory / 'before.net.xml'),
                                       junctions=set(net.junctions))
    if 'turns' not in service['data']:
        raise ValueError(service)
    result = dict(route_hash=sha256(Path(files[0]).read_bytes()).hexdigest(),
                  net_hash=sha256(Path(path).read_bytes()).hexdigest(),
                  signals=signals['status'], signal_log=signals['lines'], service=service,
                  scheduled=scheduled, seeds=seeds,
                  forced={' '.join(f['roads']): f['changes'] for f in forced},
                  receiving=sorted({k['to_lane'] for k in net.links}))
    (directory / (side + '.json')).write_text(json.dumps(result, indent=1))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    parser.add_argument('sites', type=int, nargs='*')
    parser.add_argument('--after-only', action='store_true', help='reuse an audited control')
    args = parser.parse_args()
    gc.disable()  # same as run_checks.run_all
    for site in args.sites or CHANGES:
        sides = ['after'] if args.after_only else ['before', 'after']
        for side in sides:
            audit(args.work / str(site), side)
            gc.collect()
