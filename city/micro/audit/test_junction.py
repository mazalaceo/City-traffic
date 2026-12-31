"""ASSUMED planned flows, in cars per hour."""
import csv
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

import capacity
import study
from findings import check


@pytest.mark.parametrize("conflict,merge,hours,served", [
    (True, False, 1.5, 1800), (False, False, 0.75, 2700), (False, True, 1.5, 1800)])
def test_capacity(conflict, merge, hours, served):
    turns = [{"from": "a", "to": "x", "flow": 1350, "lanes": {0}},
             {"from": "b", "to": "x" if merge else "y", "flow": 1350, "lanes": {0}}]
    j = capacity.Junction(turns, {(0, 1)} if conflict else set(), dict(a=1, b=1), dict(x=1, y=1))
    assert j.needed_time() == pytest.approx(hours)
    assert j.most_served() == pytest.approx(served)
    assert capacity.lost_share(j.k, 4, 120) == (8 / 120 if conflict else 0)


def test_drawn_lane():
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


@pytest.mark.parametrize("times", [(1, 3600), (2, 3601), (301, 3900)])
def test_busiest(times):
    rows = [(t, "a", "b", False, False, i) for i, t in enumerate(times)]
    check(study.flows_at(rows, peak=True), {("a", "b"): 2}, {("a", "b"): 1})


def test_missing_turn():
    m = SimpleNamespace(turns=lambda n: {}, lanes={})
    with pytest.raises(ValueError, match="J.*missing turn a to b.*5"):
        study.build_junction(m, "J", {("a", "b"): 5}, True)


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


def test_same_places():
    # B has the largest excess. A and C are each 60 m from B.
    result = dict(A=piece(100, 1.4), B=piece(200, 1.1), C=piece(100, 1.4))
    s = study.summary(places_map(), result, [(0, list("abc"))])
    assert s["places"] == s["places_1.0"] == 1
    check(s["places_1.2"], 1, 2)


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
    assert {v["places"] for v in variants.values()} <= {344, 345}      # the same places in every version (recounted)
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


def test_stable_places_when_worst_changes():
    m = places_map()
    base = dict(A=piece(100, 1.4), B=piece(200, 1.1), C=piece(100, 1.4))
    other = dict(base, A=piece(300, 1.6))
    groups = study.places(m, base, base)
    assert groups == [["B", "A", "C"]]
    s = study.summary(m, other, [(0, list("abc"))], groups)
    assert s["places"] == s["places_1.5"] == 1
    assert s["excess_by_place"] == 300


def test_ring_starter_and_reentry():
    m = SimpleNamespace(roundabouts=[(["M", "N"], {"r", "s"})], lanes=dict(a=1, b=1, r=1, s=1),
                        main=dict(a=True, b=True), to_node=dict(a="N", b="M", r="M", s="N", x="X"))
    routes = [(0, list("rsxarsz")), (0, list("ary")), (0, list("bsz"))]
    rows = study.passes(routes, {})(m)
    ring, = study.roundabout_results(m, rows, routes, study.GENTLE, scale=1000)
    # First visit starts on the ring. Second is one of the two streams at a.
    assert ring["entries"]["M", "b"]["circulating"] == pytest.approx(1000 + 720, abs=0.3)


def test_peak_tie_and_fraction():
    rows = [(t, a, "out", False, False, i)
            for i, (t, a) in enumerate([(4000, "b"), (3600.1, "a"), (0.2, "a")])]
    assert study.flows_at(rows, peak=True) == {("a", "out"): 2}


@pytest.mark.parametrize("change", [("w", "0", "a b"), ("v", "1", "a b"), ("v", "0", "a c")])
def test_detour_mismatch(tmp_path, change):
    # Same number of records, but ID, departure or destination changed.
    original, other = tmp_path / "planned", tmp_path / "clean"
    for path, (name, depart, edges) in [(original, ("v", "0", "a b")), (other, change)]:
        path.write_text(f'<routes><vehicle id="{name}" depart="{depart}">'
                        f'<route edges="{edges}"/></vehicle></routes>')
    with pytest.raises(ValueError, match="detour"):
        study.paired_routes(original, other)


def test_same_trips_without_loop(tmp_path):
    original, other = tmp_path / "planned", tmp_path / "clean"
    first = '<vehicle id="v" depart="0"><route edges="a x a b"/></vehicle>'
    second = '<vehicle id="w" depart="0"><route edges="c d"/></vehicle>'
    original.write_text(f"<routes>{first}{second}</routes>")
    other.write_text("<routes>" + second + first.replace("a x a b", "a b") + "</routes>")
    planned, clean = study.paired_routes(original, other)
    assert planned[0] == (0, list("axab")) and clean[1] == (0, list("ab"))


def test_missing_turn_before_filter():
    m = SimpleNamespace(connections={("a", "b")}, to_node={"a": "J"})
    with pytest.raises(ValueError, match="missing turn a to c"):
        study.passes([(0, ["a", "c"])], {})(m)
    assert len(study.passes([(0, ["a", "b"])], {})(m)["J"]) == 1


@pytest.mark.parametrize("groups", [[["A"]], [["A", "B"], ["B"]]])
def test_inconsistent_places(groups):
    with pytest.raises(ValueError, match="place"):
        study.summary(places_map(), dict(A=piece(10, 1.2), B=piece(20, 1.3)), [(0, ["a", "b"])], groups)
