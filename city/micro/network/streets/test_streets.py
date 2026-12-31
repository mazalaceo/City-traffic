"""Tests of the local-street rules on made-up streets.  Run:  pytest test_streets.py"""
import numpy as np

from street_rules import KX, KY, blocks_cars, connectivity, join_touching, split_at_barriers, why_not_for_cars
from trip_ends import concentration, draw, home_weight


def at(x, y):
    """A point x metres east and y metres north of a spot in Ulaanbaatar."""
    return 106.9 + x / KX, 47.9 + y / KY


def street(wid, nodes, **tags):
    return {"id": wid, "nodes": nodes, "tags": {"highway": "residential", **tags}}


# A small block of two-way streets (1-2-3-1) is the "main part".
BLOCK = {1: at(0, 0), 2: at(100, 0), 3: at(100, 100)}
MAIN = [street("m", [1, 2, 3, 1])]


def join(extra, points, never=()):
    pos = {**BLOCK, **points}
    ways = [dict(w) for w in MAIN + extra]
    counter = iter(range(1000, 2000))

    def new_node(lon, lat):
        n = next(counter)
        pos[n] = (lon, lat)
        return n

    joined, questions = join_touching(ways, pos, set(never), new_node)
    return ways, joined, questions, connectivity(ways)


def test_who_may_use_a_street():
    assert why_not_for_cars({"highway": "residential"}) is None
    assert why_not_for_cars({"highway": "footway"})
    assert why_not_for_cars({"highway": "service", "service": "parking_aisle"})
    assert why_not_for_cars({"highway": "residential", "access": "private"})
    assert why_not_for_cars({"highway": "residential", "access": "no", "motorcar": "yes"}) is None
    assert blocks_cars({"barrier": "gate"})
    assert not blocks_cars({"barrier": "gate", "access": "yes"})
    assert not blocks_cars({"barrier": "kerb"})


def test_gate_cuts_the_street():
    ids = iter(range(100, 200))
    ways, cuts = split_at_barriers([street(7, [4, 5, 6])], {5}, lambda n: next(ids))
    assert cuts == 1 and len(ways) == 2
    assert not set(ways[0]["nodes"]) & set(ways[1]["nodes"])


def test_street_end_lying_on_a_street_is_joined():
    ways, joined, _, state = join([street("a", [4, 5])], {4: at(50, 0.2), 5: at(50, -60)})
    assert [j[0] for j in joined] == ["end touches"] and state[5] == "main"


def test_crossing_on_the_same_level_is_joined_but_a_bridge_is_not():
    pts = {4: at(50, -40), 5: at(50, 40)}
    assert join([street("a", [4, 5])], pts)[3][5] == "main"
    assert join([street("a", [4, 5], bridge="yes")], pts)[3][5] == "cut off"


def test_near_miss_is_a_question_not_a_join():
    _, joined, questions, state = join([street("a", [4, 5])], {4: at(50, -6), 5: at(50, -60)})
    assert not joined and state[5] == "cut off" and questions[0]["gap_m"] == 6.0
    assert not join([street("a", [4, 5])], {4: at(50, -6), 5: at(50, -60)}, never=[4])[2]


def test_one_way_street_into_nowhere_is_a_trap():
    pos_state = connectivity(MAIN + [street("a", [2, 4], oneway="yes")])
    assert pos_state[4] == "one-way trap" and pos_state[1] == "main"


def test_home_weights():
    assert home_weight(10, None, None, None) == 0            # a shed
    assert home_weight(80, None, None, None) == 80           # a small house
    assert home_weight(500, "residential", "apartments", 9) == 4500
    assert home_weight(500, "education", "school", 3) == 0


def test_draw_keeps_every_car_and_uses_the_zone_weights():
    zones = np.array([0] * 1000 + [1] * 5)
    out, empty = draw(zones, {0: {"a": 3.0, "b": 1.0}}, ["f"] * 1005, np.random.default_rng(1))
    assert len(out) == 1005 and out[1000:] == ["f"] * 5 and empty == [1]
    assert 700 < out.count("a") < 800


def test_concentration():
    per_metre, share, pieces = concentration(["a"] * 100, {"a": 10.0}, total_m=1000, share=0.01)
    assert per_metre == 10 and share == 1.0 and pieces == 1
