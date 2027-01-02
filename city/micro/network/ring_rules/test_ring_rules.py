"""One car per question. Needs the maps: RING_CASES=<folder made by ring_rules.py build> python3 -m pytest -q . (skipped without them)"""
import os, pathlib, subprocess, sys, xml.etree.ElementTree as ET
import pytest
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import ring_rules as R
DATA = pathlib.Path(os.environ.get('RING_CASES', '/nowhere')); have = pytest.mark.skipif(not (DATA / 'proof.json').exists(), reason='maps not here: set RING_CASES')
NORTH_EAST = ['-653884074#1', '-1526720477', '-1526720477~1', '-1526720477~2', '-1526720477~3', '-1526720477~4', '-1526720477~5', '-1526720477~6', '-1321626623', '-1321626623~1', '-1321626623~2', '-1321626623~3', '-1321626623~4']
EAST_NORTH = ['1527901559~6', '1527901559~7', '1527901559~8', '1527901559~9', '1527901559~10', '1526814849', '1526814849~1', '1526814849~2', '1526814849~3', '1526814849~4', '1526814849~5', '1526814849~6', '653884074#0']
WEST_N = ['-1526814848#2' + s for s in ('', *(f'~{i}' for i in range(1, 8)))]; WEST_S = ['1526814848#2' + s for s in ('', *(f'~{i}' for i in range(1, 8)))]
SOUTH_W = [f'-1321626623~{i}' for i in range(5, 11)]; SOUTH_E = ['1527901559', *(f'1527901559~{i}' for i in range(1, 6))]


def drives(case, route, tmp):
    from common import BIN
    f = tmp / 'car.xml'; f.write_text(f'<routes><vehicle id="car" depart="0"><route edges="{" ".join(route)}"/></vehicle></routes>'); o = tmp / 'trip.xml'; o.unlink(missing_ok=True)
    p = subprocess.run([str(BIN / 'sumo'), '-n', str(DATA / f'{case}.net.xml.gz'), '-r', str(f), '--tripinfo-output', str(o), '--end', '900', '--no-step-log', '--xml-validation', 'never'], capture_output=True, text=True)
    return p.returncode == 0 and any(float(v.get('arrival')) >= 0 for v in ET.parse(o).getroot())


def test_pattern_picks_only_the_sides_that_are_unknown():
    ids = NORTH_EAST + EAST_NORTH + WEST_N + WEST_S + SOUTH_W + SOUTH_E + ['-1526814848#1']
    assert set(R.removed(ids, 'W')) == set(WEST_N) and set(R.removed(ids, 'S')) == set(SOUTH_W) and not R.removed(ids, '')


def test_range_of_a_share():
    assert [round(100 * x, 1) for x in R.wilson(0, 300)] == [0, 1.3] and [round(100 * x, 1) for x in R.wilson(7, 300)] == [1.1, 4.7]


@have
@pytest.mark.parametrize('case', list(R.CASES))
def test_rules_with_one_car(case, tmp_path):
    sys.path.insert(0, str(HERE.parent / 'one_way')); sides = R.CASES[case] or ''
    assert drives(case, list(R.TURN), tmp_path) == (case == 'old')                       # illegal left turn
    assert drives(case, NORTH_EAST, tmp_path) and drives(case, EAST_NORTH, tmp_path)     # confirmed two-way, in every map
    assert drives(case, WEST_S, tmp_path) and drives(case, SOUTH_E, tmp_path)
    assert drives(case, WEST_N, tmp_path) == ('W' not in sides) and drives(case, SOUTH_W, tmp_path) == ('S' not in sides)
    assert drives(case, [R.TURN[0], '40003557'], tmp_path)                               # the slip lane itself stays


@have
def test_no_trip_is_lost():
    ids = {c: [(v.get('id'), v.get('depart')) for v in ET.parse(DATA / f'{c}.trips.xml').getroot()] for c in R.CASES}
    assert len(ids['old']) == 3738 and all(x == ids['old'] for x in ids.values())
