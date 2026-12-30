#!/usr/bin/env python3
"""
SAFETY TESTS for the city model and the road-testing tool.

    python3 city/tests/check_model.py

Each test checks one thing that must always be true. If you change model.py or
test_road.py and a test turns FAIL, you probably broke something: read the one-line
explanation next to it. Finishes in about a minute. Exit code 0 = all good, 1 = something failed.
No pytest needed: this is plain Python.
"""
import contextlib
import glob
import io
import json
import pathlib
import sys
import time
import traceback

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

HERE = pathlib.Path(__file__).resolve().parent
CITY_DIR = HERE.parent
sys.path.insert(0, str(CITY_DIR / "scripts"))
sys.path.insert(0, str(CITY_DIR))
from model import City, _tree, load, make_od, solve  # noqa: E402
from test_road import apply, hours  # noqa: E402

ITERS = 250          # same as the real tool
TARGET = 0.0005      # same as the real tool
PEACE_BRIDGE = "Энхтайваны гүүр"
SCENARIOS = CITY_DIR / "scenarios"


# ---------------------------------------------------------------- helpers
def quiet_apply(city, changes):
    """`apply` prints a line per change; hide that so the test report stays readable."""
    with contextlib.redirect_stdout(io.StringIO()):
        return apply(city, changes)


def total_hours(od, skim):
    """Total time all cars spend driving (hours). Same function the real tool uses."""
    return hours(od, skim)


def solved_copy(changes, p, od):
    """Make a fresh city, apply the project, solve it. Returns (city, flow, skim, gap, trip_factor)."""
    city = City()
    _, cap_factor, trip_factor = quiet_apply(city, changes)
    city.prepare(p)
    city.cap = city.cap * cap_factor
    v, t, skim, gap = solve(city, od * trip_factor, p, iters=ITERS, target=TARGET)
    return city, v, skim, gap, trip_factor


# One shared "today" solution, calculated once and reused by the tests below.
BASE = {}


def base():
    if not BASE:
        p = json.load(open(CITY_DIR / "data" / "settings.json"))[0]
        city = City()
        city.prepare(p)
        n = len(city.length)
        free = load(np.zeros((len(city.zone),) * 2), city.ptr, city.to, city.extra, city.t0, n)[1]
        od = make_od(city, p, free)
        v, t, skim, gap = solve(city, od, p, iters=ITERS, target=TARGET)
        BASE.update(p=p, city=city, n=n, free=free, od=od, v=v, t=t, skim=skim, gap=gap)
    return BASE


# ---------------------------------------------------------------- tests
def test_route_finder():
    """Our hand-written fastest-route code gives the same times as the trusted scipy one.
    If it were wrong, every result in the project would be wrong."""
    b = base()
    c, n, nz = b["city"], b["n"], len(b["city"].zone)
    total = len(c.ptr) - 1
    # Cost of stepping into point v: the fixed extra time, plus the road's time if v is a road piece.
    src = np.repeat(np.arange(total), np.diff(c.ptr))
    w = c.extra + np.where(c.to < n, b["t"][np.minimum(c.to, n - 1)], 0.0)
    # If two entries join the same pair of points, keep the cheaper one (a sparse matrix would add them).
    key = src * total + c.to
    order = np.lexsort((w, key))
    key, w, src, to = key[order], w[order], src[order], c.to[order]
    first = np.r_[True, key[1:] != key[:-1]]
    graph = csr_matrix((w[first], (src[first], to[first])), shape=(total, total))
    starts = [n, n + nz // 2, n + nz - 1, 0, n // 2]       # a few zones and a few road pieces
    for s in starts:
        mine = _tree(s, c.ptr, c.to, c.extra, b["t"], n)[0]
        ref = dijkstra(graph, directed=True, indices=s)
        assert np.array_equal(np.isfinite(mine), np.isfinite(ref)), f"start {s}: different points reachable"
        ok = np.isfinite(ref)
        assert np.allclose(mine[ok], ref[ok], rtol=1e-9, atol=1e-6), \
            f"start {s}: biggest difference {np.abs(mine[ok] - ref[ok]).max():.3g} s"
    return f"matches scipy for {len(starts)} start points"


def test_everyone_can_reach_everyone():
    """Every neighbourhood can drive to every other one. A cut-off zone would silently lose trips."""
    b = base()
    for name, skim in (("empty roads", b["free"]), ("rush hour", b["skim"])):
        off = ~np.eye(len(skim), dtype=bool)
        bad = int((~np.isfinite(skim[off])).sum())
        assert bad == 0, f"{bad} zone pairs have no route ({name})"
    return f"all {len(b['skim'])} zones reach each other"


def test_trip_table():
    """make_od creates the right total number of trips, with no negative or broken numbers."""
    b = base()
    od, want = b["od"], b["p"]["trips"]
    assert np.isfinite(od).all(), "trip table contains NaN or infinity"
    assert (od >= 0).all(), f"negative trips found (smallest {od.min():.3g})"
    assert abs(od.sum() / want - 1) < 0.001, f"total {od.sum():.1f} vs wanted {want:.1f}"
    return f"total {od.sum():.0f} trips (wanted {want:.0f})"


def test_solver_settles():
    """The route-choice/congestion solver settles (gap < 0.002) and the gap is never meaningfully negative
    (a clearly negative gap would mean the 'saved time' bookkeeping is wrong)."""
    b = base()
    assert np.isfinite(b["gap"]), "gap is not a number"
    assert b["gap"] < 0.002, f"gap {b['gap']:.5f} is not below 0.002 after {ITERS} rounds"
    assert b["gap"] > -1e-4, f"gap is negative: {b['gap']:.6f}"
    # A second, cruder run (few rounds) must also not go meaningfully negative.
    _, _, _, gap2 = solve(b["city"], b["od"], b["p"], iters=5)
    assert gap2 > -1e-4, f"gap after 5 rounds is negative: {gap2:.6f}"
    return f"gap {b['gap']:.5f} after full run, {gap2:.5f} after 5 rounds"


def test_no_change_project():
    """A project that changes nothing (car trips x 1.0) changes total travel time by zero.
    If not, the 'before' and 'after' calculations differ by themselves and every comparison is noise."""
    b = base()
    city, v, skim, gap, f = solved_copy([{"type": "car_trips", "factor": 1.0}], b["p"], b["od"])
    h0, h1 = total_hours(b["od"], b["skim"]), total_hours(b["od"] * f, skim)
    assert abs(h1 / h0 - 1) < 1e-6, f"total time changed by {(h1 / h0 - 1) * 100:.6f} %"
    return f"change {(h1 / h0 - 1) * 100:+.8f} %"


def test_close_peace_bridge():
    """Closing the Peace Bridge leaves no cars on it, and makes everybody's total driving time longer."""
    b = base()
    city, v, skim, gap, f = solved_copy([{"type": "close", "road": PEACE_BRIDGE}], b["p"], b["od"])
    closed = np.nonzero(city.closed)[0]
    assert len(closed) > 0, "nothing was closed"
    assert (v[closed] == 0).all(), f"cars still on closed pieces: {v[closed]}"
    h0, h1 = total_hours(b["od"], b["skim"]), total_hours(b["od"], skim)
    assert h1 > h0, f"total time did not rise: {h0:.1f} -> {h1:.1f} hours"
    return f"{len(closed)} pieces closed, total time {h0:.0f} -> {h1:.0f} h ({(h1 / h0 - 1) * 100:+.2f} %)"


def test_fewer_car_trips():
    """10 % fewer car trips makes the average trip faster. If not, congestion is not working."""
    b = base()
    city, v, skim, gap, f = solved_copy([{"type": "car_trips", "factor": 0.9}], b["p"], b["od"])
    avg0 = total_hours(b["od"], b["skim"]) / b["od"].sum() * 60
    avg1 = total_hours(b["od"] * f, skim) / (b["od"] * f).sum() * 60
    assert avg1 < avg0, f"average trip {avg0:.2f} -> {avg1:.2f} min (should drop)"
    return f"average trip {avg0:.2f} -> {avg1:.2f} min"


def test_new_bridge():
    """The example bridge is really built (2 pieces, one per direction), has a sensible length, and attracts cars."""
    b = base()
    job = json.load(open(SCENARIOS / "example_new_bridge.json", encoding="utf-8"))
    city, v, skim, gap, f = solved_copy(job["changes"], b["p"], b["od"])
    n0 = b["n"]
    assert len(city.length) - n0 == 2, f"{len(city.length) - n0} new pieces, expected 2"
    km = city.length[n0:] / 1000
    assert ((km > 0.7) & (km < 1.0)).all(), f"length {km} km is outside 0.7-1.0"
    cars = float(v[n0:].sum())
    assert cars > 0, "no cars use the new bridge"
    return f"2 pieces, {km[0]:.2f} km, {cars:.0f} cars per hour"


def test_bad_inputs():
    """Impossible requests are refused or ignored safely: a road far from every junction raises an error,
    and 'remove a lane' on a one-lane road leaves it as it is."""
    c = City()
    try:
        c.add_road([[48.2, 106.5], [47.9, 106.9]])        # first end is far outside the city
    except ValueError as e:
        msg = str(e)
    else:
        raise AssertionError("add_road accepted an end far from any junction")
    # Pick one one-lane road piece and put a tiny box around its middle.
    one = int(np.nonzero(c.lanes == 1)[0][0])
    mid = (c.a[one] + c.b[one]) / 2
    box = [mid[0] - 1e-5, mid[1] - 1e-5, mid[0] + 1e-5, mid[1] + 1e-5]
    hit = c.links_on(box=box)
    assert one in hit, "test setup problem: box missed the piece"
    before = c.lanes.copy()
    quiet_apply(c, [{"type": "lanes", "add": -1, "box": box}])
    assert (c.lanes[hit][before[hit] == 1] == 1).all() and (c.lanes == before)[before == 1].all(), \
        "a one-lane piece lost its only lane"
    assert (c.lanes >= 1).all(), "some road has fewer than 1 lane"
    return f"error raised ({msg[:40]}...), {int((before[hit] == 1).sum())} one-lane piece(s) unchanged"


def test_all_scenarios_load():
    """Every scenario file in city/scenarios is valid JSON and `apply` accepts it without crashing."""
    files = sorted(glob.glob(str(SCENARIOS / "*.json")))
    assert files, "no scenario files found"
    for f in files:
        name = pathlib.Path(f).name
        job = json.load(open(f, encoding="utf-8"))
        assert "name" in job and "changes" in job, f"{name}: missing 'name' or 'changes'"
        city = City()
        try:
            quiet_apply(city, job["changes"])
        except BaseException as e:      # `apply` stops with sys.exit on bad input, so catch that too
            raise AssertionError(f"{name}: apply failed: {e!r}")
    return f"{len(files)} scenario files OK"


TESTS = [
    test_route_finder, test_everyone_can_reach_everyone, test_trip_table, test_solver_settles,
    test_no_change_project, test_close_peace_bridge, test_fewer_car_trips, test_new_bridge,
    test_bad_inputs, test_all_scenarios_load,
]


def main():
    start, failed = time.time(), 0
    for i, test in enumerate(TESTS, 1):
        t0 = time.time()
        try:
            info = test()
            print(f"PASS {i:2d}. {test.__name__}: {info}  [{time.time() - t0:.1f}s]")
        except BaseException as e:     # also catches SystemExit raised by the tool
            if isinstance(e, KeyboardInterrupt):
                raise
            failed += 1
            why = str(e) or repr(e)
            print(f"FAIL {i:2d}. {test.__name__}: {why}\n      what it protects: {(test.__doc__ or '').split(chr(10))[0].strip()}")
            if not isinstance(e, AssertionError):
                traceback.print_exc()
    print(f"\n{len(TESTS) - failed} of {len(TESTS)} tests passed in {time.time() - start:.0f} s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
