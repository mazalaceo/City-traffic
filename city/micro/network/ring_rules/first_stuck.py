"""Repeat one morning with car positions and list who stood still first and never moved again.
python3 first_stuck.py CASES_FOLDER CASE SEED WORK_FOLDER      (SOFTWARE TEST, not real traffic)"""
import gzip, math, pathlib, sys, xml.etree.ElementTree as ET
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'learn'))
ORIGIN = (32500.7, 26163.3)                                   # Zaisan bridge in map metres


def main(folder, case, seed, work):
    import simulate
    folder = pathlib.Path(folder); d = pathlib.Path(work) / f'{case}_{seed}'; d.mkdir(parents=True, exist_ok=True); net = str(folder / f'{case}.net.xml.gz')
    end = max(5399, math.ceil(max(float(v.get('depart')) for v in ET.parse(folder / f'{case}.trips.xml').getroot()) + 1800))
    fcd = d / 'fcd.xml.gz'
    if not fcd.exists():
        simulate.run_sumo(simulate.sumo_command(net, folder / f'learn_{case}' / 'frozen.rou.xml', d, 0, end, 300, int(seed), -1) + ['--threads', '1', '--collision.action', 'warn',
            '--collision.check-junctions', 'true', '--collision-output', str(d / 'collisions.xml'), '--fcd-output', str(fcd), '--device.fcd.period', '5'], d)
    finished = sum(float(v.get('arrival')) >= 0 for v in ET.parse(d / 'tripinfo.xml').getroot())
    since, last = {}, {}
    for _, e in ET.iterparse(gzip.open(fcd)):
        if e.tag != 'timestep': continue
        t = float(e.get('time')); last = {}
        for v in e:
            i = v.get('id'); last[i] = (v.get('lane'), float(v.get('pos')), float(v.get('x')) - ORIGIN[0], float(v.get('y')) - ORIGIN[1])
            if float(v.get('speed')) > .1: since.pop(i, None)
            else: since.setdefault(i, t)
        e.clear()
    Q = sorted((since[i], i, *last[i]) for i in last if i in since)
    print(case, seed, 'finished', finished, 'standing at the end', len(Q))
    for q in Q[:14]: print('  since %5.0f s  %-12s %-44s at %6.1f m  (%.0f, %.0f)' % q)


if __name__ == '__main__': main(*sys.argv[1:])
