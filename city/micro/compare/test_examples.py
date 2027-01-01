"""The example table preserves the default and shows the split's cost."""
import csv
from pathlib import Path

from inference import compare, decision


def test_split_and_unsplit_use_same_rule():
    groups = [[(5, 10)]] * 5
    assert decision(groups, 0.5, 0.5, 1) == 'CANNOT TELL'
    assert decision(groups, 0.5, 0.5, 1, alpha=0.05) == 'MET'
    assert compare(groups, 1, alpha=0.05)['answer'] == 'MET'


def test_saved_examples_complete_and_paired():
    path = Path(__file__).parent / 'evidence/examples.csv'
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 84
    for row in rows:
        for prefix in ('split', 'unsplit'):
            probabilities = [float(row[prefix + '_' + word])
                             for word in ('MET', 'BROKEN', 'CANNOT TELL')]
            assert abs(sum(probabilities) - 1) < 1e-12
            assert all(0 <= value <= 1 for value in probabilities)
        for word in ('MET', 'BROKEN'):
            assert float(row['split_' + word]) <= float(row['unsplit_' + word])
        if row['mornings'] == '5':
            assert float(row['split_CANNOT TELL']) == 1
