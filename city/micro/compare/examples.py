"""Example power table: illustration only, never owner pass proposals."""
import csv
import json
from pathlib import Path

import numpy as np

from inference import ALPHA, interval, resample
from study import COUNTS, answer_from_gate, gates, generate, sources

DESIGNS = [(5, 3), (10, 1), (10, 3), (15, 1), (20, 1), (20, 3), (40, 1)]
LIMITS = [1.0, 1.25, 1.5]
TRUTHS = [0.5, 1.0, 1.25, 2.0]


def run(target, repeats=300, draws=1000):
    populations, hashes = sources(COUNTS)
    kind, data = populations['chance_N_s42']
    rng = np.random.default_rng(8041)
    rows = []
    for mornings, seeds in DESIGNS:
        for truth in TRUTHS:
            counts = {}
            for limit in LIMITS:
                for alpha in (ALPHA, 0.05):
                    counts[limit, alpha] = dict.fromkeys(
                        ('MET', 'BROKEN', 'CANNOT TELL'), 0
                    )
            for _ in range(repeats):
                groups = generate(kind, data, mornings, seeds, truth, rng)
                seed = int(rng.integers(2**30))
                low, high = interval(resample(groups, draws, seed))
                gate = gates(groups)
                for (limit, alpha), answers in counts.items():
                    word = answer_from_gate(low, high, gate, limit, alpha)
                    answers[word] += 1
            for limit in LIMITS:
                row = {
                    'true_ratio': truth, 'example_limit': limit,
                    'mornings': mornings, 'seeds': seeds,
                }
                for prefix, alpha in [('split', ALPHA), ('unsplit', 0.05)]:
                    for word, count in counts[limit, alpha].items():
                        row[prefix + '_' + word] = count / repeats
                rows.append(row)
        print(f'{mornings}x{seeds}: examples complete', flush=True)
    with target.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    settings = {
        'status': 'ASSUMED', 'source': 'chance_N_s42 empirical lift variation',
        'examples_not_proposals': True, 'repeats': repeats, 'draws': draws,
        'seed': 8041, 'inputs_sha256': hashes,
    }
    target.with_suffix('.json').write_text(json.dumps(settings, indent=2) + '\n')
    print(f'{len(rows)} example rows; split and unsplit answers paired')


if __name__ == '__main__':
    run(Path('city/micro/compare/evidence/examples.csv'))
