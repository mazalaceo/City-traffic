"""Zaisan ring with the road rules confirmed by the owner (2 January 2027), and the cases for the sides that are still UNKNOWN.

python3 ring_rules.py build SOURCE.net.xml.gz TRIPS.xml OUT_FOLDER    makes the maps and trip tables
python3 ring_rules.py run OUT_FOLDER CASE FIRST LAST                  ten learning mornings (once), then mornings FIRST..LAST-1
python3 ring_rules.py report OUT_FOLDER FIRST LAST                    table of what happened

CONFIRMED (owner): east and north side two-way, one lane each way; the sharp left turn at the south end of the bridge is illegal.
UNKNOWN: west and south side. So there are four maps, none of them preferred. SOFTWARE TEST, not real traffic.
"""
import collections, csv, json, math, os, pathlib, random, re, shutil, sys, xml.etree.ElementTree as ET
HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'close_turn'), str(HERE.parent / 'one_way'), str(HERE.parents[1] / 'learn')]
TURN = ('158818796#0', '-1136910766#1')                      # slip lane -> back to the south: illegal (owner)
WEST = [r'-1526814848#2(~\d+)?']                             # northbound pieces of the west side
SOUTH = [r'-1321626623~(5|6|7|8|9|10)']                      # westbound pieces of the south side; its east end is the bend at 749322869 (ASSUMED)
FORWARD = {'W': r'1526814848#2(~\d+)?', 'S': r'1527901559(~[1-5])?'}
# Directions of the one-way cases are those of the 2023 rule by day: west side to the south, south side to the east.
CASES = {'old': None, 'both2': '', 'west1': 'W', 'south1': 'S', 'ring1': 'WS'}
NAMES = {'old': 'map before today (left turn open, all sides two-way)', 'both2': 'left turn closed, all sides two-way', 'west1': 'as both2, west side one-way',
         'south1': 'as both2, south side one-way', 'ring1': 'as both2, west and south side one-way'}

EXTRA = ['noslip']                                           # diagnosis only, see PLAN.md; map made with close_turn/remove_turn.py


def removed(ids, sides):
    out = {}
    for side, patterns in (('W', WEST), ('S', SOUTH)):
        if side in sides:
            for e in ids:
                if any(re.fullmatch(p, e) for p in patterns): out[e] = side
    return out


def build(source, trips, out):
    from common import attrs, blocks, digest, write_map
    from make_one_way import prune
    from move_ends import nearest, point_at, points, position
    import remove_turn
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, out / 'old.net.xml.gz'); shutil.copyfile(trips, out / 'old.trips.xml')
    base = out / 'both2.net.xml.gz'
    if base.exists(): raise SystemExit('refusing to overwrite ' + str(base))
    remove_turn.write(remove_turn.remove(remove_turn.read(source), *TURN), base); shutil.copyfile(trips, out / 'both2.trips.xml')
    head, parts = blocks(base)
    lanes = {attrs(t)['id']: ET.fromstring(t).find('lane') for tag, t in parts if tag == 'edge' and 'from' in attrs(t)}
    roads = {e: (points(l.get('shape')), float(l.get('length'))) for e, l in lanes.items()}
    proof = dict(source=digest(source), trips=digest(trips), both2=digest(base))
    for case, sides in CASES.items():
        if not sides: continue
        gone = removed(roads, sides); kept, _ = prune(head, parts, gone, cut=True); write_map(out / f'{case}.net.xml.gz', head, kept)
        tree = ET.parse(trips); rows = []
        for v in tree.getroot():                             # a start or end on a vanished direction moves straight across the same street
            for key, pos in (('from', 'departPos'), ('to', 'arrivalPos')):
                e = v.get(key)
                if e not in gone: continue
                shape, length = roads[e]; xy = point_at(shape, position(v.get(pos), length, pos), length)
                (d, q), new = min((nearest(*[roads[r][0], xy, roads[r][1]]), r) for r in roads if re.fullmatch(FORWARD[gone[e]], r))
                v.set(key, new); v.set(pos, f'{q:.3f}'); rows.append(dict(id=v.get('id'), end=key, old=e, new=new, metres=round(d, 1)))
        tree.write(out / f'{case}.trips.xml', encoding='utf-8')
        with open(out / f'{case}.moved.csv', 'w') as f: w = csv.DictWriter(f, ['id', 'end', 'old', 'new', 'metres']); w.writeheader(); w.writerows(rows)
        proof[case] = dict(net=digest(out / f'{case}.net.xml.gz'), roads_removed=sorted(gone), ends_moved=len(rows), farthest_m=max(r['metres'] for r in rows))
    (out / 'proof.json').write_text(json.dumps(proof, indent=1)); return proof


def run(out, case, first, last):
    out = pathlib.Path(out).resolve(); os.environ.update(NUMBA_CACHE_DIR=str(out / ('numba_' + case)), NUMBA_NUM_THREADS='1', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    import learning, simulate
    net, trips = str(out / f'{case}.net.xml.gz'), str(out / f'{case}.trips.xml'); old = simulate.sumo_command
    command = lambda *a: old(*a) + ['--threads', '1', '--collision.action', 'warn', '--collision.check-junctions', 'true', '--collision-output', str(a[2]) + '/collisions.xml']
    simulate.sumo_command = command; end = max(5399, math.ceil(max(float(v.get('depart')) for v in ET.parse(trips).getroot()) + 1800))
    folder = out / ('learn_' + case); folder.mkdir(exist_ok=True); frozen = folder / 'frozen.rou.xml'
    if not frozen.exists():
        L = learning.Learner(learning.load_config(dict(net=net, trips=trips, seed=42, days=10, end_s=end, time_to_teleport_s=-1, keep_raw_days=1)), folder)
        while L.day < 10:
            r = L.run_day(); print('LEARN', case, {k: r.get(k) for k in ('day', 'scheduled', 'finished', 'never_entered')}, flush=True)
        shutil.copyfile(folder / 'day_010/routes.rou.xml', frozen)
    for seed in range(first, last):
        d = out / 'eval' / f'{case}_{seed}'; target = d / 'r.json'
        if target.exists(): continue
        d.mkdir(parents=True, exist_ok=True); simulate.run_sumo(command(net, frozen, d, 0, end, 300, seed, -1), d)
        T = ET.parse(d / 'tripinfo.xml').getroot(); n = collections.Counter()
        for v in T:
            entered = float(v.get('depart')) >= 0; arrived = float(v.get('arrival')) >= 0
            n.update(scheduled=1, entered=entered, finished=arrived, drive_delay=max(0, float(v.get('timeLoss'))), entry_wait=max(0, float(v.get('departDelay'))))
        where = collections.Counter(re.sub(r'^:|_\d+_\d+$', '', x.get('lane')) for x in ET.parse(d / 'collisions.xml').getroot())
        for f in d.iterdir(): f.unlink()
        target.write_text(json.dumps(dict(case=case, seed=seed, end=end, **n, collisions=dict(where)))); print(case, seed, n['finished'], flush=True)


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / 2 / n; h = z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return max(0, (c - h) / d), min(1, (c + h) / d)


def report(out, first, last):
    rows = []
    for case in [*CASES, *EXTRA]:
        if not (pathlib.Path(out) / 'eval' / f'{case}_{first}' / 'r.json').exists(): continue
        R = [json.loads((pathlib.Path(out) / 'eval' / f'{case}_{s}' / 'r.json').read_text()) for s in range(first, last)]; n = len(R)
        lock = sum(r['finished'] < r['scheduled'] for r in R); a, b = wilson(lock, n); delay = [(r['drive_delay'] + r['entry_wait']) / r['scheduled'] for r in R]
        rng = random.Random(1); boot = sorted(sum(rng.choices(delay, k=n)) / n for _ in range(4000)); where = collections.Counter()
        for r in R: where.update(r['collisions'])
        rows.append(dict(case=case, mornings=n, not_all_finished=lock, low_pct=round(100 * a, 1), high_pct=round(100 * b, 1), fewest_finished=min(r['finished'] for r in R), scheduled=R[0]['scheduled'],
                         delay_mean_s=round(sum(delay) / n, 1), delay_low_s=round(boot[100], 1), delay_high_s=round(boot[3899], 1), delay_median_s=round(sorted(delay)[n // 2], 1),
                         entry_wait_s=round(sum(r['entry_wait'] for r in R) / n / R[0]['scheduled'], 1), collisions_per_morning=round(sum(where.values()) / n, 2), places=json.dumps(dict(where.most_common(4)))))
    with open(pathlib.Path(out) / 'table.csv', 'w') as f: w = csv.DictWriter(f, rows[0]); w.writeheader(); w.writerows(rows)
    for r in rows: print(r)
    return rows


if __name__ == '__main__':
    what, *a = sys.argv[1:]
    if what == 'build': print(json.dumps(build(*a), indent=1))
    elif what == 'run': run(a[0], a[1], int(a[2]), int(a[3]))
    elif what == 'report': report(a[0], int(a[1]), int(a[2]))
