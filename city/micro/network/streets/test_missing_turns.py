"""Tests of the OpenStreetMap check for missing turns.  Run:  pytest test_missing_turns.py"""
from missing_turns import OsmRoads, arrows_say
from roadnet import Restrictions
from summary_shares import group
from uturns import OSM


def osm(points, ways):
    """points {id: (east metres, north metres)}; ways {id: (nodes, tags)} near Ulaanbaatar."""
    nodes = [{"type": "node", "id": i, "lon": 106.9 + x / 74700, "lat": 47.9 + y / 111200}
             for i, (x, y) in points.items()]
    return OSM(nodes + [{"type": "way", "id": w, "nodes": n, "tags": t} for w, (n, t) in ways.items()])


# Road 10 runs east into point 2; road 30 leaves point 2 northwards (a normal left turn).
POINTS = {1: (-60, 0), 2: (0, 0), 3: (0, 60), 4: (80, 0), 5: (80, 20), 6: (-60, 20)}
LEFT = {10: ([1, 2], {"oneway": "yes"}), 30: ([2, 3], {"oneway": "yes"})}
# No link at point 2: the car must go on to 4, cross over to 5 and come back west, then turn right.
AROUND = {10: ([1, 2, 4], {"oneway": "yes"}), 11: ([4, 5], {"oneway": "yes"}),
          12: ([5, 6], {"oneway": "yes"}), 31: ([6, 3], {"oneway": "yes"})}


def step(a, b, way):
    return (a, b, way)


def test_direct_left_turn_found():
    roads = OsmRoads(osm(POINTS, LEFT), Restrictions())
    assert roads.path([step(1, 2, 10)], {step(2, 3, 30)}, 0.0, 90.0)


def test_going_past_and_coming_back_is_not_direct():
    roads = OsmRoads(osm(POINTS, AROUND), Restrictions())
    assert roads.path([step(1, 2, 10)], {step(6, 3, 31)}, 0.0, 90.0) is None


def test_restriction_blocks_the_turn():
    member = lambda t, r, role: {"type": t, "ref": r, "role": role}
    ban = Restrictions([{"type": "relation", "tags": {"restriction": "no_left_turn"},
                         "members": [member("way", 10, "from"), member("node", 2, "via"), member("way", 30, "to")]}])
    roads = OsmRoads(osm(POINTS, LEFT), ban)
    assert roads.path([step(1, 2, 10)], {step(2, 3, 30)}, 0.0, 90.0) is None


def test_lane_arrows():
    assert arrows_say(["left", "through"], "left") is True
    assert arrows_say(["through", "through;right"], "left") is False
    assert arrows_say(["", "right"], "left") is None
    assert arrows_say(None, "left") is None


def test_planner_choice_is_not_counted_as_legitimate():
    row = {"category": "planner avoiding congestion", "how": "round other roads", "missed_from": "", "missed_to": ""}
    assert group(row, {})[0] == "planner"
