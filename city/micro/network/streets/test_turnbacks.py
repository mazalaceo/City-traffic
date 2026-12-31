"""Tests of each turn-back rule on tiny made-up maps.  Run:  pytest test_turnbacks.py"""
import pytest

from roadnet import RoadNet, Restrictions, turn_backs
from tiny import build, two_way
from turnbacks import Explainer, read_routes
from uturns import OSM, audit, reachable_pairs, write_copy

# A crossroads: Main street runs west-east through junction 2, Side street goes north from it.
#                4
#                |  (30)
#        1 --10-- 2 --20-- 3
NODES = {"1": (0, 0), "2": (500, 0), "3": (900, 0), "4": (500, 400)}
STREETS = two_way([("10", "1", "2", "Main"), ("20", "2", "3", "Main"), ("30", "2", "4", "Side")])
EMPTY_OSM = OSM([])


def explainer(path, rules=None, osm=EMPTY_OSM, loaded=None):
    net = RoadNet(path)
    return net, Explainer(net, osm, rules or Restrictions(), loaded)


def only_turn_back(net, route):
    found = turn_backs(net, route)
    assert len(found) == 1
    return found[0]


def no_left(kind="no_left_turn"):
    member = lambda t, r, role: {"type": t, "ref": r, "role": role}
    return Restrictions([{"type": "relation", "tags": {"restriction": kind},
                          "members": [member("way", 10, "from"), member("node", 2, "via"), member("way", 30, "to")]}])


def test_missing_left_turn(tmp_path):
    net, ex = explainer(build(str(tmp_path), NODES, STREETS, delete=[("10", "30")]))
    route = ["10", "20", "-20", "30"]        # go past, turn round at the far end, come back and turn right
    i, j = only_turn_back(net, route)
    assert ex.explain(route, i, j)[0] == "forced by map: a turn at an earlier crossroads is not in the converted map"


def test_banned_left_turn_is_named(tmp_path):
    net, ex = explainer(build(str(tmp_path), NODES, STREETS, delete=[("10", "30")]), rules=no_left())
    route = ["10", "20", "-20", "30"]
    i, j = only_turn_back(net, route)
    assert ex.explain(route, i, j)[0].endswith("banned on the map")


def test_start_on_the_wrong_side(tmp_path):
    net, ex = explainer(build(str(tmp_path), NODES, STREETS))
    route = ["-10", "10", "20"]              # starts heading west, although the trip goes east
    i, j = only_turn_back(net, route)
    assert ex.explain(route, i, j)[0] == "trip start is on the other side of the street"


def test_made_by_rerouting(tmp_path):
    net, ex = explainer(build(str(tmp_path), NODES, STREETS))
    final, original = ["10", "20", "-20", "30"], ["10", "30"]
    i, j = only_turn_back(net, final)
    assert ex.explain(final, i, j, original=original, at_entry=original)[0] == \
        "re-routing: added while the car was on its way"
    assert ex.explain(final, i, j, original=original, at_entry=final)[0] == \
        "re-routing: new route chosen when the car entered"


def test_bend_is_not_a_turn_back(tmp_path):
    nodes = {"1": (0, 0), "2": (300, 0), "3": (0, 60)}           # a hairpin in the road itself
    streets = [("10", "1", "2", "Loop"), ("20", "2", "3", "Loop", [(300, 0), (340, 0), (340, 60), (0, 60)])]
    net, ex = explainer(build(str(tmp_path), nodes, streets))
    route = ["10", "20"]
    i, j = only_turn_back(net, route)
    assert ex.explain(route, i, j)[0].startswith("not a turn-back")


def test_read_vehroute(tmp_path):
    f = tmp_path / "v.xml"
    f.write_text('<vehicle id="a">\n<routeDistribution>\n<route replacedOnEdge="" edges="10 30"/>\n'
                 '<route replacedOnEdge="10" edges="10 20"/>\n<route edges="10 20 -20"/>\n'
                 '</routeDistribution>\n</vehicle>\n')
    car, final, original, entry = next(read_routes(str(f)))
    assert (car, final, original, entry) == ("a", ["10", "20", "-20"], ["10", "30"], ["10", "20"])


# ---- the U-turn check ------------------------------------------------------------
def verdicts(net, rules=None):
    return {(r["from"], r["to"]): r["verdict"] for r in audit(net, EMPTY_OSM, rules or Restrictions())}


def test_uturn_verdicts(tmp_path):
    net = RoadNet(build(str(tmp_path), NODES, STREETS))
    v = verdicts(net)
    assert v["20", "-20"] == "KEEP"          # a dead end: the only way out
    assert v["10", "-10"] == "UNKNOWN"       # at the crossroads nothing says yes or no


def test_mapped_lane_and_ban(tmp_path):
    net = RoadNet(build(str(tmp_path), NODES, STREETS))
    osm = OSM([{"type": "way", "id": 10, "nodes": [1, 2], "tags": {"turn:lanes": "reverse|through"}}])
    rows = {(r["from"], r["to"]): r["verdict"] for r in audit(net, osm, Restrictions())}
    assert rows["10", "-10"] == "KEEP"
    member = lambda t, r, role: {"type": t, "ref": r, "role": role}
    ban = Restrictions([{"type": "relation", "tags": {"restriction": "no_u_turn"},
                         "members": [member("way", 10, "from"), member("node", 2, "via"), member("way", 10, "to")]}])
    assert verdicts(net, ban)["10", "-10"] == "FORBID"


def test_removing_a_uturn_keeps_places_reachable(tmp_path):
    path = build(str(tmp_path), NODES, STREETS)
    net = RoadNet(path)
    out = str(tmp_path / "copy.net.xml")
    write_copy(path, [("10", "-10")], out, str(tmp_path), net=net)
    new = RoadNet(out)
    assert "-10" not in new.succ["10"]
    pairs = [(a, b) for a in net.length for b in net.length]
    assert reachable_pairs(new, pairs) == reachable_pairs(net, pairs)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
