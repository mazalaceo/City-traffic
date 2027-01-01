"""Read real saved SOFTWARE TEST outputs through the current parser."""
from pathlib import Path

import pytest

from measures import collect
from tool import read_options

HERE = Path(__file__).resolve().parent
FOLDERS = sorted((HERE / 'evidence/tiny').glob('pieces*'))
FOLDERS += [HERE / 'evidence/review/early']


@pytest.mark.parametrize('folder', FOLDERS, ids=lambda p: str(p.relative_to(HERE / 'evidence')))
def test_real_saved_output(folder):
    result = collect(folder/'routes.xml', folder/'tripinfo.xml', folder/'fcd.xml.gz', folder/'sumo.log', 0,
        301, 1)
    assert result["delay_lower"] <= result["delay_upper"] <= 301
    assert result['values']['lifts'] == 0
    assert result['values']['stand300'] == (0 if folder.name == 'early' else 2)
    assert result['values']['not_finished'] == (0 if folder.name == 'early' else 3)
    trip, trace = read_options(folder/'tripinfo.xml'), read_options(folder/'fcd.xml.gz')
    for key in ('seed', 'route-files', 'begin', 'end', 'step-length', 'precision', 'fcd-output'):
        assert trip[key] == trace[key]
