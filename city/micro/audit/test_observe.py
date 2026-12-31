"""ASSUMED taps and recorded positions, measured in seconds and metres."""
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import from_sim
import how_much
import measure
import runfiles
from findings import bug, check


def light(t, event):
    return dict(t=t, event=event)


def car(t, last=False, big=False):
    return dict(t=t, event="car", lane=1, big=big, last=last)


def cycle(t):
    return [light(t, "green"), light(t + 20, "yellow"), light(t + 23, "red")]


def measured(taps):
    return measure.measure(sorted(taps, key=lambda x: x["t"]))


def test_edges_and_flags():
    taps = cycle(0) + [car(-1), car(0), car(2), car(4), car(6), car(8), car(13),
                       car(15, big=True), car(18, last=True), car(19), car(20), car(23)]
    taps += cycle(30) + [light(40, "disturbed"), car(30)] + cycle(60) + [car(60)]
    m = measured(taps)
    assert m["left_out"] == [(30, "marked disturbed")]
    assert [m[k]["value"] for k in ("cycle", "green", "yellow", "red", "go")] == [30, 20, 3, 7, 23]
    lane = m["lanes"][1]
    assert lane["cars"]["value"] == 11 and lane["cars"]["n"] == 1
    assert lane["on_yellow"]["total"] == lane["on_red"]["total"] == 1
    assert lane["big"] == 1
    assert m["headway"]["value"] == m["headway_median"]["value"] == 3.5
    assert m["headway"]["holes"] == 1 and m["headway"]["cars"] == 2
    assert m["headway"]["range"] is None


def test_ranges_and_units():
    # Values 1..5 have sample variance 2.5, so the mean's standard error is sqrt(0.5).
    mean = measure.mean_of(float)
    half = 2.776 * 0.5**0.5
    assert measure.jackknife_range([1, 2, 3, 4, 5], mean, 3) == pytest.approx((3-half, 3+half))
    rows = [dict(gap_sum=2, gap_count=1, fourth=10), dict(gap_sum=7, gap_count=2, fourth=16)]
    assert how_much.headway_of(rows) == 3
    assert how_much.lost_of(rows) == 1
    assert measured(how_much.made_up_taps(5, 7, error=0))["cycle"]["value"] == 140


@bug("measure.py:283 drops valid steady gaps from cycles with a big first car")
def test_lost_uses_reported_headway():
    taps = cycle(0) + [car(t, last=t == 12) for t in (3, 5, 7, 10, 12)]
    taps += cycle(30) + [car(t, big=t == 33, last=t == 44) for t in (33, 35, 37, 40, 44)]
    m = measured(taps)
    assert m["headway"]["value"] == 3 and m["headway"]["cars"] == 2
    check(m["lost"]["value"], 10 - 4 * 3, 2)


@bug("measure.py:182-183,295,351-352 reports zero crossed despite observed final yellow and red")
def test_final_totals():
    lane = measured(cycle(0) + [car(21), car(24)])["lanes"][1]
    check([lane[k]["total"] for k in ("on_yellow", "on_red")], [1, 1], [0, 0])


def record(monkeypatch, states, frames, start=0, end=100, length=100):
    link = dict(frm="a", to="b", from_lane="a_0", to_lane="b_0", tl="J",
                li=0, dir="s", crossing=False, chain=[":J_0_0"])
    onward = dict(link, frm="b", to="c", from_lane="b_0", to_lane="c_0",
                  tl=None, chain=[":K_0_0"])
    net = SimpleNamespace(links=[link, onward], edges={"a": {"to": "J"}, "b": {"to": "K"}},
                          lanes={"a_0": dict(index=0, length=length), "b_0": dict(index=0, length=2)})
    monkeypatch.setattr(from_sim, "Net", lambda path: net)
    monkeypatch.setattr(from_sim, "car_sizes", lambda *args: (lambda v: (5, 2), None))
    monkeypatch.setattr(runfiles, "find", lambda *args: "fcd")
    monkeypatch.setattr(runfiles, "options_used", lambda path: {"net-file": "net"})
    monkeypatch.setattr(runfiles, "light_states", lambda d: {i: {"J": s} for i, s in enumerate(states)})
    monkeypatch.setattr(runfiles, "positions", lambda d: enumerate(frames))
    return from_sim.taps_from_run(".", "a", start, end)[1]


def frame(lane="a_0", pos=99, speed=0):
    return {"v": (0, 0, 0, speed, lane, pos)}


def test_wheels_and_speed(monkeypatch):
    frames = [frame(speed=5/3.6), frame(":J_0_0", 3, 4)]
    taps = record(monkeypatch, "rG", frames)
    assert taps[-1] == car(0.5)
    assert taps[1]["value"] == 0


@bug("from_sim.py:83-88 tests the raw light label before subtracting the step")
def test_time_cut(monkeypatch):
    taps = record(monkeypatch, "rGyrrG", [{}] * 6, 1, 5)
    events = [(x["event"], x["t"]) for x in taps if x["event"] != "queue"]
    check(events, [("yellow", 1), ("red", 2), ("green", 4)], [("green", 0), ("yellow", 1), ("red", 2)])


@bug("from_sim.py:111-114 loses a crossing already inside the next junction")
@pytest.mark.parametrize("lane", [":K_0_0", "c_0"])
def test_short_exit(monkeypatch, lane):
    # Only exit b is 2 m long. Both junctions fit in this 12 m step.
    taps = record(monkeypatch, "rG", [frame(), frame(lane, 2, 12)])
    check(sum(x["event"] == "car" for x in taps), 1, 0)


@bug("from_sim.py:130-139 attaches L to every visit of the same vehicle")
def test_two_visits(monkeypatch):
    frames = [frame(), frame(":J_0_0", 3, 4)]
    # Follow the same car around a loop and back onto the approach.
    frames += [frame("b_0", 1, 4), frame(":K_0_0", 3, 4), frame("c_0", 3, 4), frame("c_0", 7, 4)]
    frames += [frame(pos=pos, speed=4) for pos in range(3, 99, 4)]
    frames += [frame(speed=4), frame(":J_0_0", 3, 4)]
    taps = record(monkeypatch, "rGyy" + "r" * 27 + "G", frames)
    check([x["last"] for x in taps if x["event"] == "car"], [True, False], [True, True])


@bug("from_sim.py:101-103,133-137 missing frame becomes a measured empty queue")
def test_missing_frame(monkeypatch):
    try:
        taps = record(monkeypatch, "rrG", [{}])
    except runfiles.Missing:
        return
    check([x["value"] for x in taps if x["event"] == "queue"], [], [0])


@bug("tap.html:127-131 rounds seconds without carrying to the next minute")
def test_clock_rollover():
    source = (Path(measure.__file__).parent / "tap.html").read_text()
    functions = source[source.index("const pad ="):source.index("function say(")]
    js = "const session={meta:{clock_at_zero:0}};\n" + functions
    js += "console.log(videoTime(59.999),clockOf(59.999));"
    clock = subprocess.check_output(["node", "-e", js], text=True, timeout=10).strip()
    check(clock, "1:00.00 00:01:00.00", "0:60.00 00:00:60.00")


@bug("from_sim.py:133-137 caps Q at 20 but selects L from beyond the visible queue")
def test_visible_queue(monkeypatch):
    # Replay 21 arrivals in order. Only the first 20 are treated as seen.
    frames = []
    for t in range(43):
        cars = {}
        for i in range(21):
            pos = 199 - 8*i + 4*max(0, t-1)
            if pos <= 203:
                lane = "a_0" if pos < 200 else ":J_0_0"
                cars[str(i)] = (pos, 0, 0, 4 if t > 1 else 0, lane, pos % 200)
        frames.append(cars)
    taps = record(monkeypatch, "r" + "G"*42, frames, length=200)
    cars = [x for x in taps if x["event"] == "car"]
    marked = [i for i, x in enumerate(cars, 1) if x["last"]]
    assert len(cars) == 21
    assert [x["value"] for x in taps if x["event"] == "queue"] == [20]
    check(marked, [20], [21])


def test_last_green_only():
    taps = [light(0, "green"), light(20, "yellow")] + [car(t) for t in range(1, 6)]
    m = measured(taps)
    assert m["green"]["value"] == 20
    assert m["cycle"]["n"] == m["lanes"][1]["cars"]["n"] == 0
    assert m["headway"]["n"] == m["lost"]["n"] == 0
    assert m["lanes"][1]["no_mark"] == 1


@bug("measure.py:321-322 infers too few crossings from zero eligible gaps")
def test_big_fourth():
    taps = cycle(0) + [car(t, big=t == 8, last=t == 10) for t in (2, 4, 6, 8, 10)] + cycle(30)
    m = measured(taps)
    assert m["lanes"][1]["cars"]["value"] == 5 and m["lanes"][1]["no_mark"] == 0
    assert m["headway"]["cars"] == 0
    check("no green had 5 or more cars" in measure.report("test", {}, m), False, True)
