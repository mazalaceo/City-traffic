"""Round 3 for R43 (PLAN3.md): run ONCE, after comparison 1 is judged. Same program and tests as round 2. SOFTWARE TEST.

python3 round3.py COMPARISON_FOLDER       repeats the last morning of each D sequence, cuts out R43, runs and judges
python3 round3.py judge                   repeats the verdict from the kept data"""
import gzip
import json
import lzma
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import round2
from common import EVIDENCE, HERE

NEEDED, DAY = 16, 12                                # below 16 mornings: no verdict; 12 = last morning of a sequence
MEASURE = '<additional><edgeData id="e" period="300" file="/dev/null"/></additional>'


def crossing():
    """Name of the joined junction that gets the light."""
    turns = json.loads((EVIDENCE / 'R43_patch.json').read_text())['geometry']['turns']
    name, = {t['via'].lstrip(':').rsplit('_', 2)[0] for t in turns}
    return name


def is_stacked(one, two, tested):
    """Opposite directions are a drawing fault, unless both cars are inside the crossing under test."""
    turn = abs((one[2] - two[2] + 180) % 360 - 180)
    inside = [car[4].startswith(':') and car[4][1:].rsplit('_', 2)[0] == tested for car in (one, two)]
    return turn > round2.OPPOSITE and not all(inside)


def same_trips(old, new):
    """Every car has the same departure, arrival and delay in both trip files."""
    def table(path):
        with (gzip.open if str(path).endswith('.gz') else open)(path, 'rb') as stream:
            return {e.get('id'): tuple(e.get(k) for k in ('depart', 'arrival', 'timeLoss', 'departDelay'))
                    for _, e in ET.iterparse(stream) if e.tag == 'tripinfo'}
    return table(old) == table(new)


def repeat_morning(comparison, seed):
    """Run one finished city morning again, because its arrival times were not kept. It must come out identical."""
    kept, folder = Path(comparison) / f'seed_{seed}/D/day_{DAY:03}', round2.source_folder(f'D_c{seed}', DAY)
    if (folder / 'ready').exists():
        return
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    with lzma.open(kept / 'routes.rou.xml.xz') as packed, open(folder / 'routes.rou.xml', 'wb') as out:
        shutil.copyfileobj(packed, out)
    (folder / 'measure.add.xml').write_text(MEASURE)
    command = json.loads((kept / 'command.json').read_text())
    for flag in ('--fcd-output', '--fcd-output.attributes'):
        if flag in command:                         # the counter of standing cars only listened; it is not needed here
            at = command.index(flag)
            del command[at:at + 2]
    for flag, name in (('-r', 'routes.rou.xml'), ('-a', 'measure.add.xml'), ('--tripinfo-output', 'tripinfo.xml'),
                       ('--vehroute-output', 'vehroute.xml'), ('--log', 'sumo.log')):
        command[command.index(flag) + 1] = str(folder / name)
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not same_trips(kept / 'tripinfo.xml.gz', folder / 'tripinfo.xml'):
        raise ValueError(f'The repeated morning {seed} differs from the original')
    (folder / 'ready').write_text('identical trips\n')


def main():
    tested = crossing()
    round2.PLAN, round2.OUT = HERE / 'PLAN3.md', EVIDENCE / 'round3.json.gz'
    round2.SUMMARY, round2.WORK2 = EVIDENCE / 'round3_summary.json', HERE / 'work2/round3'
    round2.PLACES, round2.DAYS = ('R43',), (DAY,)
    round2.source_folder = lambda family, day: HERE / 'work2/round3/city' / family / f'day_{day:03}'
    round2.is_stacked = lambda one, two: is_stacked(one, two, tested)
    if sys.argv[1] == 'judge':
        with gzip.open(round2.OUT, 'rt') as stream:
            round2.FAMILIES = tuple(sorted({r['family'] for r in json.load(stream)}))
        sys.argv[1:] = ['judge']
    else:
        comparison = Path(sys.argv[1])
        if not (comparison / 'result.json').exists():
            raise SystemExit('Comparison 1 is not judged yet. PLAN3.md: this test runs only afterwards.')
        seeds = [s for s in range(101, 121) if (comparison / f'seed_{s}/D/complete.json').exists()]
        if len(seeds) < NEEDED:
            raise SystemExit(f'Only {len(seeds)} mornings, {NEEDED} needed: no verdict')
        for seed in seeds:
            repeat_morning(comparison, seed)
            city = round2.source_folder(f'D_c{seed}', DAY)
            if (city / 'vehroute.xml').exists():
                round2.cut_demand(f'D_c{seed}', DAY)
                (city / 'vehroute.xml').unlink()    # large, and no longer needed
        round2.FAMILIES = tuple(f'D_c{s}' for s in seeds)
    round2.main()


if __name__ == '__main__':
    main()
