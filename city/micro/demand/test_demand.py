"""Small artificial maps plus independent checks on the published counts."""
import csv
import gzip
from pathlib import Path
import subprocess

import numpy as np
import pytest
import shapely as geo
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from routing import Router, check_routes, count_cars, loads
from streets import Network, outside, passenger, street_ok
from study import check, select
from summarize import difference, robust, squares
from weights import RULES, SEEDS, prepare, spread

HERE = Path(__file__).parent


@pytest.fixture(scope="module", autouse=True)
def build():
    binary = HERE / "paths.so"
    if not binary.exists() or binary.stat().st_mtime < (HERE / "paths.cpp").stat().st_mtime:
        subprocess.run(["g++", "-std=c++20", "-O3", "-shared", "-fPIC", "paths.cpp",
                        "-o", "paths.so"], cwd=HERE, check=True)


def test_access():
    road = {"type": "highway.residential", "id": "123"}
    assert street_ok(road, 1, 5)
    for change in [{"id": ":12_0"}, {"function": "internal"}, {"bridge": "yes"}, {"is_bridge": "yes"},
                   {"name": "гүүр"}, {"name": "Bridge"}, {"id": "1-AddedOnRampEdge"},
                   {"ramp": "yes"}, {"type": "highway.motorway"}, {"type": "highway.trunk"},
                   {"type": "highway.primary_link"}, {"type": "highway.motorway_link"}]:
        assert not street_ok(road | change, 1, 5)
    assert not street_ok(road, 2, 5)
    assert not street_ok(road, 1, 20)
    assert not passenger({"disallow": "passenger"})
    assert not passenger({"allow": "bus"})
    tree = geo.STRtree([geo.box(1, 1, 4, 4)])
    assert outside(tree, [[2, 2], [4, 1], [6, 4], [7, 1]]).tolist() == [False]*3 + [True]


def test_net(tmp_path):
    # One legal turn through two internal lanes, and one bus-only turn.
    path = tmp_path / "tiny.xml.gz"
    with gzip.open(path, "wt") as file:
        file.write('''<net>
        <edge id="a" from="x" to="y" type="highway.residential">
          <lane id="a_0" speed="5" length="20" shape="0,0 20,0"/></edge>
        <edge id="b" from="y" to="x" type="highway.residential">
          <lane id="b_0" speed="5" length="20" shape="20,3 0,3"/></edge>
        <edge id=":y" function="internal"><lane id=":y_0" speed="1" length="4"/></edge>
        <edge id=":i" function="internal"><lane id=":i_0" speed="2" length="2"/></edge>
        <junction id="x" type="priority" x="0" y="0" shape="0,0 0,3 -2,0"/>
        <junction id="y" type="priority" x="20" y="0" shape="20,0 20,3 22,0"/>
        <connection from="a" to="b" fromLane="0" toLane="0" via=":y_0"/>
        <connection from=":y" to="b" fromLane="0" toLane="0" via=":i_0"/>
        <connection from=":i" to="b" fromLane="0" toLane="0"/>
        <connection from="b" to="a" fromLane="0" toLane="0" allow="bus"/>
        </net>''')
    net = Network(path)
    assert net.turns[0, 1] == 9_000_000
    assert net.turns[1, 0] == 0


def test_spread():
    xy = np.array([[0, 0], [220, 0], [400, 0]])
    weight = np.array([[4.], [6.], [8.]])
    doors = np.array([[0, 0], [50, 0]])
    totals, lost = spread(xy, weight, doors, np.array([1., 3.]))
    assert totals[:, 0].tolist() == [1, 9]
    assert lost.tolist() == [8]


def test_every_draw():
    centres = np.array([[0., 0.], [1000., 0.]])
    doors = np.array([[0, 0], [10, 0], [999, 0], [1100, 0]])
    edge = np.arange(len(doors), dtype=np.int32)
    zones = np.array([[0, 1], [1, 0]] * 30)
    values = np.ones((2, 6))
    values[1, 3] = 0
    tables, info = prepare(centres, doors, np.ones(4), centres, values, zones)
    assert info["fallback_zone_column_trips"] == [(1, 3, 30)]
    turns = csr_matrix(np.roll(np.eye(4, dtype=np.int64), 1, axis=1))
    router = Router(turns)
    allowed = np.ones(4, bool)
    for rule in RULES:
        for seed in SEEDS:
            ref = select(tables, zones, "reference", seed, edge)
            ids = select(tables, zones, rule, seed, edge, ref)
            assert np.array_equal(ids, select(tables, zones, rule, seed, edge, ref))
            side = 0 if rule == "places" else 1
            assert np.array_equal(ids[:, side], ref[:, side])
            actual = cKDTree(centres).query(doors[ids])[1]
            check(zones, actual, ids, allowed)
            assert np.array_equal(np.unique(zones, axis=0, return_counts=True)[1],
                                  np.unique(actual, axis=0, return_counts=True)[1])
            counts = loads(router, edge, ids[:, 0].copy(), ids[:, 1].copy())
            assert counts.sum() >= len(zones)
    router.close()
    with pytest.raises(ValueError, match="zone pair"):
        check(zones, actual[::-1], ids, allowed)
    with pytest.raises(ValueError, match="forbidden"):
        check(zones, actual, ids, ~allowed)


def test_fastest_paths():
    # Compare all ordered pairs, including ties, with an independent algorithm.
    rng = np.random.default_rng(1)
    n = 90
    table = rng.integers(1, 100, (n, n), dtype=np.int64)
    table[rng.random(table.shape) > .055] = 0
    table[np.arange(n), np.roll(np.arange(n), 1)] = 40
    np.fill_diagonal(table, 0)
    turns = csr_matrix(table)
    a, b = np.where(~np.eye(n, dtype=bool))
    start, end = a.astype(np.int32), b.astype(np.int32)
    router = Router(turns)
    offsets, path = router.batch(start, end)
    times = check_routes(turns, start, end, offsets, path)
    assert np.array_equal(times, dijkstra(turns)[a, b])
    again = router.batch(start, end)
    assert np.array_equal(again[1], path)
    # A repeated junction on a route contributes only one car.
    assert count_cars(router, np.zeros(n, np.int32), offsets, path).tolist() == [len(a)]
    router.close()


def test_reject_bad_routes():
    turns = csr_matrix(np.array([[0, 0], [4, 0]], np.int64))
    router = Router(turns)
    a, b = np.array([[0], [1]], np.int32)
    with pytest.raises(ValueError, match="no route"):
        router.batch(a, b)
    with pytest.raises(ValueError, match="route bounds"):
        check_routes(turns, a, b, np.array([0, 2]), np.array([0, 1, 0]))
    with pytest.raises(ValueError, match="illegal turn"):
        check_routes(turns, a, b, np.array([0, 2]), np.array([0, 1]))
    router.close()


def test_statistics():
    assert difference(np.array([5, 1]), np.array([3, 2, 1])) == 2
    assert len(set(squares(np.array([[499.9, 0], [500, 0], [0, 500]])))) == 3
    assert robust(np.array([95, 105]))
    assert not robust(np.array([94, 106]))


@pytest.mark.parametrize("table", ["streets", "squares"])
def test_published_totals(table):
    with gzip.open(HERE / "results" / f"{table}.csv.gz", "rt") as file:
        rows = csv.reader(file)
        skip = 1 if table == "streets" else 2
        header = next(rows)[skip:]
        assert len(header) == 2 * (1 + len(RULES)*len(SEEDS))
        counts = np.array([row[skip:] for row in rows], dtype=np.int64)
    assert np.all(counts.sum(axis=0) == 87841)
    assert counts.min() >= 0
    columns = dict(zip(header, counts.T))
    with (HERE / "results/movement.csv").open() as file:
        for row in csv.DictReader(file):
            side = row["side"]
            end = columns[f"{row['rule']}_{row['seed']}_{side}"]
            seed = "-" if row["against"] == "supplied" else row["seed"]
            other = columns[f"{row['against']}_{seed}_{side}"]
            assert np.count_nonzero(end) == int(row[table])
            assert end.max() == int(row[table[:-1] + "_peak"])
            moved = np.maximum(end - other, 0).sum()
            assert moved == int(row[table[:-1] + "_redistributed"])


def test_published_junction_ranges():
    with (HERE / "results/junctions.csv").open() as file:
        rows = list(csv.DictReader(file))
    with (HERE / "results/draws.csv").open() as file:
        draws = list(csv.DictReader(file))
    assert [int(r["rank"]) for r in rows[:20]] == list(range(1, 21))
    for row in rows:
        groups = [d for d in draws if d["junction"] == row["junction"]]
        assert [d["rule"] for d in groups] == list(RULES)
        values = np.array([[int(d[str(s)]) for s in SEEDS] for d in groups])
        assert values.min() == int(row["min"])
        assert values.max() == int(row["max"])
        assert values.mean() == float(row["mean"])
        assert np.ptp(values, axis=1).max() == int(row["max_within_rule_span"])
        assert robust(values) == (row["robust"] == "PASS")


def test_crossing_on_second_lane():
    from streets import crossing_streets

    a = geo.LineString([(0, 0), (5, 0)])
    b = geo.LineString([(0, 1), (5, 1)])
    c = geo.LineString([(2, 0.5), (2, 3)])
    roads = ["wide", "wide", "side"]
    ends = [("u", "v"), ("u", "v"), ("x", "y")]
    assert crossing_streets(roads, ends, [a, b, c]) == {"wide", "side"}
    ends[2] = ("v", "y")
    assert not crossing_streets(roads, ends, [a, b, c])


def test_zone_labels_and_unchanged_side():
    from audit import check_draw, check_label

    assert check_label([1, 2], {0, 1}, {2})
    assert not check_label([1, 2], {1}, {2})
    with pytest.raises(ValueError, match="incompatible"):
        check_label([1, 2], {0}, {2})

    pairs = np.array([[1, 2], [1, 3]])
    ids = np.array([[0, 1], [0, 2]])
    pos = np.ones_like(ids, dtype=float)
    xy = np.ones((2, 2, 2))
    ref = dict(ids=ids, pos=pos.copy(), points=xy)
    with pytest.raises(ValueError, match="totals"):
        check_draw(pairs, pairs[:, ::-1], ids, pos, xy, (0, 5), ref, [])
    pos[0, 0] += 0.001
    with pytest.raises(ValueError, match="paired"):
        check_draw(pairs, pairs, ids, pos, xy, (0, 5), ref, [])
    xy[0, 0] = 2
    with pytest.raises(ValueError, match="fallback"):
        check_draw(pairs, pairs, ids, pos, xy, (0, 4), None, [(1, 0, 2)])


def test_twentieth_redraw(monkeypatch):
    import study

    attempts = iter([0] * 20 + [1])
    monkeypatch.setattr(study, "draw", lambda *args: np.array([[0, next(attempts)]]))
    ids = select([], np.array([[0, 1]]), "reference", 42, np.array([0, 1]))
    assert ids.tolist() == [[0, 1]]


def test_completed_checks():
    import json

    info = json.loads((HERE / "results/inputs.json").read_text())
    assert info["joined"] == info["connector_compatible"] == 87841
    assert info["zone_pairs"] == 14394
    with (HERE / "results/checks.csv").open() as file:
        rows = list(csv.DictReader(file))
    assert [(r["rule"], int(r["seed"])) for r in rows] == [(r, s) for r in RULES for s in SEEDS]
    for row in rows:
        assert int(row["routes"]) == int(row["repeated_trips"]) == 87841
        assert int(row["screened_ends"]) == 2 * 87841
        assert int(row["turns"]) >= 87841
        assert int(row["scipy_comparisons"]) == 4
        assert int(row["nonempty_pairs"]) == info["zone_pairs"]
        assert int(row["unchanged_ends"]) == (0 if row["rule"] == "reference" else 87841)
        for col, key in zip(RULES[row["rule"]], ("fallback_starts", "fallback_ends")):
            expected = sum(n for _, k, n in info["fallback_zone_column_trips"] if k == col)
            assert int(row[key]) == expected


def test_all_used_status_and_ranking():
    with gzip.open(HERE / "results/all_used.csv.gz", "rt") as file:
        rows = list(csv.DictReader(file))
    with (HERE / "results/junctions.csv").open() as file:
        selected = list(csv.DictReader(file))
    previous = float("inf")
    for rank, row in enumerate(rows, 1):
        assert int(row["rank"]) == rank
        value = float(row["mean"])
        assert 0 < value <= previous
        previous = value
        means = [float(row[r]) for r in RULES]
        assert round(sum(means) / len(means), 2) == value
        assert (min(means), max(means)) == (float(row["min_rule_mean"]), float(row["max_rule_mean"]))
        span = int(row["max"]) - int(row["min"])
        assert (10 * span <= value) == (row["robust"] == "PASS")
    for row in selected:
        full = rows[int(row["rank"]) - 1]
        assert all(row[k] == full[k] for k in full.keys() & row.keys())


def test_collision_preserves_paired_side(monkeypatch):
    import study

    # An initial collision with the reference end must retry the start.
    reference = np.array([[0, 1]])
    for rule, first, retry, expected in [
        ("footprint", [1, 2], [3, 0], [3, 1]),
        ("places", [1, 0], [2, 3], [0, 3]),
    ]:
        attempts = iter([first, retry])
        monkeypatch.setattr(study, "draw", lambda *args: np.array([next(attempts)]))
        ids = select([], np.array([[0, 1]]), rule, 42, np.arange(4), reference)
        assert ids.tolist() == [expected]


def test_published_paired_sides():
    with (HERE / "results/movement.csv").open() as file:
        rows = [r for r in csv.DictReader(file) if r["against"] == "reference"]
    assert len(rows) == 40
    for row in rows:
        fixed = "start" if row["rule"] == "places" else "end"
        if row["side"] == fixed:
            for key in ("moved_points", "street_redistributed", "square_redistributed",
                        "mean_m", "median_m", "p95_m"):
                assert float(row[key]) == 0
