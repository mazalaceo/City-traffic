"""ASSUMED planned flows, in cars per hour."""
import csv
import json
import math
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

import capacity
import study
from findings import bug, check


@pytest.fixture
def solver(monkeypatch):
    # Pass the thread limit through SciPy to HiGHS.
    monkeypatch.setattr(capacity, "linprog", partial(capacity.linprog, options={"threads": 1}))


@pytest.mark.filterwarnings("ignore:Unrecognized options detected.*threads")
@pytest.mark.parametrize("conflict,merge,hours,served", [
    (True, False, 1.5, 1800), (False, False, 0.75, 2700), (False, True, 1.5, 1800)])
def test_capacity(solver, conflict, merge, hours, served):
    turns = [{"from": "a", "to": "x", "flow": 1350, "lanes": {0}},
             {"from": "b", "to": "x" if merge else "y", "flow": 1350, "lanes": {0}}]
    j = capacity.Junction(turns, {(0, 1)} if conflict else set(), dict(a=1, b=1), dict(x=1, y=1))
    assert j.needed_time() == pytest.approx(hours)
    assert j.most_served() == pytest.approx(served)
    assert capacity.lost_share(j.k, 4, 120) == (8 / 120 if conflict else 0)


@pytest.mark.filterwarnings("ignore:Unrecognized options detected.*threads")
def test_drawn_lane(solver):
    turns = [{"from": "a", "to": e, "flow": 1000, "lanes": {0}} for e in "xy"]
    j = capacity.Junction(turns, set(), dict(a=2), dict(x=1, y=1), any_lane=False)
    assert j.needed_time() == pytest.approx(2000 / 1800)
    assert 2000 - j.most_served() == pytest.approx(200)


def test_passes():
    m = SimpleNamespace(to_node=dict(a="J", b="K", c="L"))
    rows = study.passes([(5, list("abcd"))], dict(a=10, b=20, c=30))(m)
    assert rows["J"] == [(15, "a", "b", True, False, 0)]
    assert rows["L"] == [(65, "c", "d", False, True, 0)]
    assert study.flows_at(rows["J"], drop_local=True) == {}
    assert study.flows_at(rows["K"], drop_local=True, scale=0.5) == {("b", "c"): 0.5}
    assert capacity.entry_capacity(0, 2, 4, 2.5) == 2880
    assert capacity.entry_capacity(3600, 1, 4, 2) == pytest.approx(1800 * math.exp(-3))


@bug("study.py:111-112 misses an hour that starts between five-minute marks")
@pytest.mark.parametrize("times", [(1, 3600), (2, 3601), (301, 3900)])
def test_busiest(times):
    rows = [(t, "a", "b", False, False, i) for i, t in enumerate(times)]
    check(study.flows_at(rows, peak=True), {("a", "b"): 2}, {("a", "b"): 1})


@bug("study.py:133-134 silently drops wanted cars on an unknown turn")
def test_missing_turn():
    m = SimpleNamespace(turns=lambda n: {}, lanes={})
    try:
        j, _, _ = study.build_junction(m, "J", {("a", "b"): 5}, True)
    except ValueError:
        return
    check(sum(v["flow"] for v in j.mov), 5, 0)


def places_map():
    def node(name):
        return SimpleNamespace(getCoord=lambda: ("ABC".index(name) * 60, 0))
    return SimpleNamespace(net=SimpleNamespace(getNode=node), to_node=dict(a="A", b="B", c="C"))


def piece(excess, ratio):
    return dict(main=True, kind="crossing", ratio=ratio, excess=excess)


def test_union_and_excess():
    result = dict(A=piece(100, 1.1), B=piece(200, 1.2))
    s = study.summary(places_map(), result, [(0, list("abc")), (0, ["a"])])
    assert (s["over_1.0"], s["places_1.0"], s["trips_1.0"]) == (2, 1, 0.5)
    assert (s["excess"], s["excess_by_place"], s["over_1.2"]) == (300, 200, 0)


@bug("study.py:250-276 regroups a single place into two at a stricter threshold")
def test_same_places():
    # B has the largest excess. A and C are each 60 m from B.
    result = dict(A=piece(100, 1.4), B=piece(200, 1.1), C=piece(100, 1.4))
    s = study.summary(places_map(), result, [(0, list("abc"))])
    assert s["places"] == s["places_1.0"] == 1
    check(s["places_1.2"], 1, 2)


@bug("study.py:185-200 assigns earlier circulation to the last entry of a repeat trip")
def test_second_entry():
    # Each row represents 1000 trips. A admits 1440 / 2000. Half of those circulate at M.
    m = SimpleNamespace(roundabouts=[(["N", "M"], {"r", "s"})], lanes=dict(a=1, b=1, r=1, s=1),
                        main=dict(a=True, b=True), to_node=dict(a="N", b="M", r="M", s="N", x="X"))
    routes = [(0, list("arsxbsz")), (0, list("ary"))]
    rows = study.passes(routes, {})(m)
    ring, = study.roundabout_results(m, rows, routes, study.GENTLE, scale=1000)
    assert ring["entries"]["N", "a"]["can"] == 1440
    check(ring["entries"]["M", "b"]["circulating"], pytest.approx(720, abs=0.3),
          pytest.approx(788.47, abs=0.01))


def test_published_tables():
    # Compare only stored outputs. Rounded ratios cannot recover strict thresholds.
    results = Path(study.__file__).parent / "results"
    variants = json.loads((results / "summary.json").read_text())["variants"]
    data = variants["generous"]
    assert variants["1500 per lane"]["places"] == 346
    assert (data["junctions"], data["places"], data["places_1.0"], data["excess_by_place"]) == (435, 345, 8, 4549)
    with (results / "junctions.csv").open() as f:
        rows = list(csv.DictReader(f))
    with (results / "top30.csv").open() as f:
        top = list(csv.DictReader(f))
    assert len(rows) == data["junctions"]
    assert len({r["place"] for r in rows}) == data["places"]
    assert len(top) == len({r["place"] for r in top}) == 30
    assert sum(int(r["excess"]) > 0 for r in top) == data["places_1.0"]
    assert sum(int(r["excess"]) > 0 for r in rows) == data["over_1.0"]
    worst = {}
    for row in rows:
        key = row["place"]
        worst[key] = max(worst.get(key, 0), int(row["excess"]))
    assert sum(v > 0 for v in worst.values()) == 8
    assert all(int(row["excess"]) == worst[row["place"]] for row in top)
    print("Stored pieces", len(rows), "places", len(worst), "sum of rounded worst deficits", sum(worst.values()))
    # Eight rounded numbers may differ from the rounded sum by up to four.
    assert abs(sum(int(r["excess"]) for r in top) - data["excess_by_place"]) <= 4


def test_peak_exact_hour():
    rows = [(t, "a", "b", False, False, i) for i, t in enumerate((0, 3600))]
    assert study.flows_at(rows, peak=True) == {("a", "b"): 1}
