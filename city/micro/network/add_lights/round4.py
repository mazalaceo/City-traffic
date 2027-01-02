"""Round 4 for R43 (PLAN4.md): the light with no lane changes inside the crossing. Run ONCE. SOFTWARE TEST.

python3 round4.py COMPARISON_FOLDER       builds the repaired cut-out, repeats morning 11 of each D sequence, runs and judges"""
import gzip
import json
import re
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import round2
import round3
from common import EVIDENCE, HERE, WORK

MOVEMENTS = ('1', '6', '10', '14')                  # the straight movements with two or more lanes side by side
SEEDS, DAY, PIECES = range(101, 121), 11, 9
MOST_COLLISIONS = 1                                 # ASSUMED, fixed in PLAN4.md: in all 20 mornings together


def stay_in_lane(text, crossing):
    """Forbid lane changes on the inner lanes of one crossing (only police and the like may). Returns text and number of lanes."""
    pattern = r'<lane id=":%s_(?:%s)_\d+"[^>]*?/>' % (re.escape(crossing), '|'.join(MOVEMENTS))
    return re.subn(pattern, lambda m: m[0][:-2].rstrip() + ' changeLeft="authority" changeRight="authority"/>', text)


def build(source, target, crossing):
    with gzip.open(source, 'rt') as stream:
        text, count = stay_in_lane(stream.read(), crossing)
    if count != PIECES:
        raise ValueError(f'{count} lanes found, {PIECES} expected')
    with open(target, 'wb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as out:
        out.write(text.encode())


def settings():
    """Same program and tests as rounds 2 and 3, with this plan's mornings, cases and files."""
    tested = round3.crossing()
    round3.DAY, home = DAY, HERE / 'work2/round4'
    round2.PLAN, round2.OUT, round2.SUMMARY, round2.WORK2 = (
        HERE / 'PLAN4.md', EVIDENCE / 'round4.json.gz', EVIDENCE / 'round4_summary.json', home)
    round2.PLACES, round2.DAYS, round2.CASES = ('R43',), (DAY,), ('none', 'none2', 'rule', 'fixed')
    round2.FAMILIES = tuple(f'D_c{s}' for s in SEEDS)
    round2.source_folder = lambda family, day: home / 'city' / family / f'day_{day:03}'
    round2.is_stacked = lambda one, two: round3.is_stacked(one, two, tested)
    return tested


def prepare(comparison, seed):
    settings()
    round3.repeat_morning(comparison, seed)
    return seed


def main():
    tested, comparison = settings(), Path(sys.argv[1])
    if not (comparison / 'result.json').exists():
        raise SystemExit('Comparison 1 is not judged yet')
    if round2.SUMMARY.exists():
        raise SystemExit('Round 4 has already been judged; PLAN4.md allows one run')
    build(WORK / 'R43_rule.net.xml.gz', WORK / 'R43_fixed.net.xml.gz', tested)
    with ProcessPoolExecutor(4) as pool:
        for seed in pool.map(prepare, [comparison] * len(SEEDS), SEEDS):
            print('identical repeat', seed, flush=True)
    for family in round2.FAMILIES:
        paths = round2.source_folder(family, DAY) / 'vehroute.xml'
        if paths.exists():
            round2.cut_demand(family, DAY)
            paths.unlink()                          # large, no longer needed
    round2.main()
    with gzip.open(round2.OUT, 'rt') as stream:
        result = round2.summary(json.load(stream))['R43']
    total = round(result['numbers']['fixed']['collisions'][1] * len(SEEDS))
    accepted = result['verdict']['fixed'] == 'NO EXTRA FAULT SHOWN' and total <= MOST_COLLISIONS
    print(f'collisions with the repair in all mornings: {total}; R43 enters the provisional map:', 'YES' if accepted else 'NO')
    shutil.rmtree(round2.WORK2 / 'city')


if __name__ == '__main__':
    main()
