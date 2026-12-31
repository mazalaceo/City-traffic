"""ASSUMED positions on a straight street. Freeze the original decision before testing its explanation."""
from types import SimpleNamespace

import pytest

from stuck import find_stuck


def street(cause):
    # Five metres cannot store a whole car and gap. Two cars fill the next 15 m.
    net = SimpleNamespace(lanes={}, links=[], junctions={})
    roads = ["in", "five", "fifteen", "out"]
    positions = {"in": [("first", 99)], "fifteen": [("tail", 7.5), ("head", 15)]}
    if cause == "empty":
        positions.pop("fifteen")
    if cause == "space":
        positions["fifteen"] = [("head", 15)]
    x = 0
    cars = {}
    for edge, length in zip(roads, [100, 5, 15, 100]):
        lane = edge + "_0"
        net.lanes[lane] = dict(edge=edge, length=length, index=0, shape=[(x, 0), (x + length, 0)])
        for v, pos in positions.get(edge, []):
            cars[v] = dict(lane=lane, pos=pos, speed=0, x=x + pos, y=0, angle=90)
        x += length
    for a, b in zip(roads, roads[1:]):
        signal = "C" if a == "fifteen" and cause in ("red", "give-way") else None
        net.links.append(dict(frm=a, to=b, from_lane=a + "_0", to_lane=b + "_0",
                              chain=[], crossing=False, tl=signal, li=0, junction=a, request=0))
    if cause == "circle":
        net.links[-1].update(to="in", to_lane="in_0")
        # The exit loops back to a full approach.
        for i in range(1, 13):
            pos = 99 - i * 7.5
            cars[str(i)] = dict(lane="in_0", pos=pos, speed=0, x=pos, y=0, angle=90)
        roads[-1] = "in"
    return net, cars, roads


def check(cause, release=False):
    net, cars, roads = street(cause)
    routes = {v: (roads, [], 0) for v in cars}
    frames = [(t, {} if release and t >= 380 else cars) for t in range(0, 401, 10)]
    lights = [(t, {"C": "r" if cause == "red" else "g"}) for t, _ in frames]
    return find_stuck(net, frames, routes, lambda v: (5, 1.8), lights, 360)


@pytest.mark.parametrize("cause, words", [
    ("red", "red"), ("give-way", "waits on a give-way"), ("full", "way out full"), ("circle", "circle"),
])
def test_explain_short_queue(cause, words):
    found = check(cause)
    groups = {tuple(g["cars"]): g for g in found["groups"]}
    counts = {ids: g["queued"] for ids, g in groups.items()}
    assert counts == ({("first",): 14} if cause == "circle" else {("first",): 0, ("head",): 1})
    assert found["moving_front"] == 0
    why = groups["first",]["reason"]
    assert words in why and "head" in why, why


@pytest.mark.parametrize("cause", ["empty", "space"])
def test_do_not_bridge_a_gap(cause):
    first = next(g for g in check(cause)["groups"] if g["cars"] == ["first"])
    assert first["reason"] == "unknown"


def test_released_queue_still_passes():
    found = check("red", release=True)
    assert not found["groups"] and not found["moving_front"]


def test_ambiguous_exit_and_moving_tail_stay_unknown():
    for case in ("ambiguous", "moving"):
        net, cars, roads = street("red")
        if case == "ambiguous":
            net.lanes["fifteen_1"] = dict(net.lanes["fifteen_0"], index=1)
            net.links.append(dict(net.links[1], to_lane="fifteen_1"))
        else:
            cars["tail"]["speed"] = 1
        routes = {v: (roads, [], 0) for v in cars}
        frames = [(t, cars) for t in range(0, 401, 10)]
        found = find_stuck(net, frames, routes, lambda v: (5, 1.8), [], 360)
        first = next(g for g in found["groups"] if g["cars"] == ["first"])
        assert first["reason"] == "unknown"


@pytest.mark.parametrize("state, expected", [({"C": "r"}, "red"), ({}, "unknown")])
def test_recent_head_only_uses_recorded_evidence(state, expected):
    net, cars, roads = street("red")
    routes = {v: (roads, [], 0) for v in cars}
    frames = [(t, cars if t >= 380 else {"first": cars["first"]}) for t in range(0, 401, 10)]
    lights = [(t, state) for t, _ in frames]
    found = find_stuck(net, frames, routes, lambda v: (5, 1.8), lights, 360)
    assert [g["cars"] for g in found["groups"]] == [["first"]]
    why = found["groups"][0]["reason"]
    assert "head" in why and expected in why


@pytest.mark.parametrize("case", ["two_links", "moving_head", "missing_state", "gap"])
def test_no_false_red_at_far_end(case):
    net, cars, roads = street("red")
    state = {"C": "rG"}
    if case == "two_links":
        net.lanes["out_1"] = dict(net.lanes["out_0"], index=1)
        net.links.append(dict(net.links[-1], to_lane="out_1", li=1))
    elif case == "moving_head":
        cars["head"]["speed"] = 1
    elif case == "missing_state":
        state = {}
    else:
        # A distant car is on the route but there is space for another car.
        lane = net.lanes["fifteen_0"]
        lane.update(length=45, shape=[(105, 0), (150, 0)])
        cars["head"].update(pos=45, x=150)
    routes = {v: (roads, [], 0) for v in cars}
    frames = [(t, cars) for t in range(0, 401, 10)]
    found = find_stuck(net, frames, routes, lambda v: (5, 1.8), [(t, state) for t, _ in frames], 360)
    reasons = {g["cars"][0]: g["reason"] for g in found["groups"]}
    assert "way out full" in reasons["first"] and "red" not in reasons["first"]
    if case in ("two_links", "missing_state"):
        assert reasons["head"] == "unknown"


def test_two_short_exits_follow_each_leaders_own_route():
    net, cars, roads = street("full")
    # The first car's trip ends at the first queue. Its leader goes on.
    net.links.pop()
    for a, b, length, x in [("fifteen", "short", 5, 120), ("short", "last", 15, 125)]:
        net.lanes[b + "_0"] = dict(edge=b, length=length, index=0, shape=[(x, 0), (x + length, 0)])
        net.links.append(dict(frm=a, to=b, from_lane=a + "_0", to_lane=b + "_0",
                              chain=[], crossing=False, tl=None, li=0, junction=a, request=0))
    net.links.append(dict(frm="last", to="out", from_lane="last_0", to_lane="out_0",
                          chain=[], crossing=False, tl="J", li=0, junction="last", request=0))
    net.lanes["out_0"]["shape"] = [(140, 0), (240, 0)]
    for name, pos in [("back", 7.5), ("front", 15)]:
        cars[name] = dict(lane="last_0", pos=pos, speed=0, x=125 + pos, y=0, angle=90)
    routes = {v: (["fifteen", "short", "last", "out"], [], 0) for v in cars}
    routes["first"] = (roads[:3], [], 0)
    frames = [(t, cars) for t in range(0, 401, 10)]
    result = find_stuck(net, frames, routes, lambda v: (5, 1.8), [(t, {"J": "r"}) for t, _ in frames], 360)
    assert {g["cars"][0]: g["queued"] for g in result["groups"]} == {"first": 0, "head": 1, "front": 1}
    first = next(g for g in result["groups"] if g["cars"] == ["first"])
    assert first["reason"] == "way out full: front (red)"
