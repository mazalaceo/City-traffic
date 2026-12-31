"""Small maps, arbitrary metres, no real streets."""
from collections import Counter
import math
import subprocess
from pathlib import Path

import pytest
from shapely.geometry import LineString

from evidence import Evidence
from moves import Candidates, Move, reroute
from network import Edge, Network, Router
from split import split
from study import best_move


HERE = Path(__file__).resolve().parent
LIB = HERE / "scratch/paths.so"


@pytest.fixture(scope="module", autouse=True)
def compile_if_needed():
    source = HERE / "../../demand/paths.cpp"
    if not LIB.exists() or source.stat().st_mtime > LIB.stat().st_mtime:
        LIB.parent.mkdir(exist_ok=True)
        subprocess.run(["g++", "-std=c++20", "-O3", "-fPIC", "-shared", source, "-o", LIB],
                       check=True)


def toy(nodes, roads, directions):
    edges, turns = [], {}
    for k, (a, b, name) in enumerate(roads):
        line = LineString([nodes[a], nodes[b]])
        kind = "primary" if name else "residential"
        edges.append(Edge(str(k), a, b, line.length, 10, kind, str(k), name, line))
    for i, direction in enumerate(directions):
        turns[i, i+1] = round(edges[i].length*100000), 0, direction
    net = Network(edges, turns, nodes)
    router = Router(net, LIB)
    return router, (router.path(0, len(edges)-1, check=True), 0, edges[-1].length)


def test_missing_left():
    router, trip = toy({"s": (0,-100), "1": (0,0), "e": (100,0), "w": (-100,0)},
                       [("s","1",""), ("1","e","A"), ("e","1","A"), ("1","w","A")], "rts")
    net = router.net
    best = best_move(router, Candidates(net), trip, Counter())
    move, (saved, seconds, path, _, _) = best
    assert (move.a, move.b, path, saved, seconds) == (0,3,[0,3],200,20)
    assert (0,3) not in net.turns and router.path(0,3) == trip[0]
    driven, chord, parts, credit, error = split(net, trip, trip, best)
    assert driven == 400 and parts[2] == credit == 200 and error < 1e-6
    assert sum(parts) == pytest.approx(400-math.sqrt(20000))
    assert Evidence([], []).classify(net.edges[0], net.edges[3])[0] == "UNKNOWN"
    rule = dict(id=51, tags=dict(type="restriction", restriction="no_left_turn"),
                members=[dict(role=r, type=t, ref=n) for r,t,n in
                         [("from","way",0), ("via","node",1), ("to","way",3)]])
    osm = Evidence([], [rule])
    assert osm.classify(net.edges[0], net.edges[3]) == ("MAPPED", "restriction 51 no_left_turn")
    assert not osm.restriction(net.edges[0], net.edges[1])
    with pytest.raises(ValueError, match="already possible"):
        reroute(router, trip, Move(0,1,"turn"))
    router.close()


def test_one_way_pair():
    router, trip = toy({"s": (0,-80), "a": (0,0), "b": (100,0), "c": (100,20), "d": (-100,20)},
                       [("s","a",""), ("a","b","A"), ("b","c","B"), ("c","d","A")], "rll")
    net = router.net
    best = best_move(router, Candidates(net), trip, Counter())
    m, result = best
    assert m.kind == "cross" and m.skip_b == 100
    assert result[:2] == (200,18)
    assert split(net, trip, trip, best)[2][2] == 200
    roads = [dict(type="way", id=i, tags=dict(oneway="yes", name="A")) for i in (1,3)]
    assert Evidence(roads, []).classify(net.edges[0], net.edges[3], net.edges[1])[0] == "MAPPED"
    assert Evidence(roads[:1], []).classify(net.edges[0], net.edges[3], net.edges[1])[0] == "UNKNOWN"
    router.close()


def test_dead_end():
    router, trip = toy({"a": (0,0), "b": (100,0), "c": (-100,0)},
                       [("a","b",""), ("b","a",""), ("a","c","A")], "ts")
    route = trip[0], 40, 70
    driven, chord, parts, _, _ = split(router.net, route, route)
    assert (driven, chord, parts) == (230,110,[0,0,0,120,0])
    router.close()


def test_river():
    # Banks 30 m apart. Only bridge 500 m east. A shorter jump proves nothing.
    router, trip = toy({"s": (0,-50), "a": (0,0), "b": (500,0), "c": (500,30),
                        "d": (0,30), "e": (0,80)},
                       [("s","a",""), ("a","b","S"), ("b","c","bridge"),
                        ("c","d","N"), ("d","e","")], "rllr")
    net = router.net
    best = best_move(router, Candidates(net), trip, Counter())
    m, result = best
    river = LineString([(-100,15), (600,15)])
    assert net.edges[2].line.crosses(river)
    assert LineString([net.xy["a"],net.xy["d"]]).crosses(river)
    assert m.kind == "gap" and result[0] == 1000
    assert Evidence([], []).classify(net.edges[m.a], net.edges[m.b])[0] == "UNKNOWN"
    assert split(net, trip, trip, best)[3] == 1000
    assert (0,4) not in net.turns
    router.close()


def test_reverse_setting_and_restricted_turn():
    router, trip = toy({"s": (0,0), "7": (100,0), "e": (200,0)},
                       [("s","7","A"), ("7","e","A"), ("e","7","A"), ("7","s","A")], "sts")
    net = router.net
    a, b = net.edges[0], net.edges[3]
    b.way = a.way
    assert Evidence([], []).classify(a,b)[0] == "UNKNOWN"
    assert Evidence([], [], True).classify(a,b)[0] == "OUR CHOICE"
    ban = dict(id=8, tags=dict(type="restriction", restriction="no_u_turn"),
               members=[dict(role=r, type=t, ref=n) for r,t,n in
                        [("from","way",0), ("via","node",7), ("to","way",0)]])
    assert Evidence([], [ban], True).classify(a,b)[0] == "MAPPED"
    assert split(net, trip, trip)[1] == 0
    router.close()


def test_two_local_ends():
    router, trip = toy({"a": (0,0), "b": (0,100), "c": (100,100), "d": (100,0)},
                       [("a","b",""), ("b","c","A"), ("c","d","")], "rr")
    route = trip[0], 30, 70
    assert split(router.net, route, route)[:3] == (240,100,[70,70,0,0,0])
    with pytest.raises(ValueError):
        split(router.net, (trip[0], -1, 50), trip)
    router.close()


def test_duplicate_vehicle(tmp_path):
    from prepare import records
    file = tmp_path / "input.xml"
    file.write_text('<routes><vehicle id="v1"/><vehicle id="v1"/></routes>')
    with pytest.raises(ValueError, match="duplicate"):
        list(records(file, "vehicle"))


def test_reversing_only_the_start():
    from access import reversed_end
    router, trip = toy({"a": (0,0), "b": (100,0), "c": (-100,0)},
                       [("a","b",""), ("b","a",""), ("a","c","A")], "ts")
    router.net.edges[1].way = router.net.edges[0].way
    route = trip[0], 40, 70
    b, pos, saved = reversed_end(router, route, 0, (40,0))
    assert (b,pos) == (1,60)
    assert saved == pytest.approx((120,12))
    assert reversed_end(router, route, 1, (-70,0)) is None
    router.close()


def test_no_time_gain_does_not_count():
    router, trip = toy({"a": (0,0), "b": (100,0), "c": (100,100), "d": (200,100)},
                       [("a","b",""), ("b","c","A"), ("c","d","")], "lr")
    # New turn is straight but slower than using the middle street.
    assert reroute(router, trip, Move(0,2,"gap")) is None
    router.close()


def test_raw_ways_at_gap():
    # Opposing one-way ways touch the two nodes. The side streets are absent.
    roads = [dict(type="node", id=i, lat=y, lon=x) for i,(x,y) in enumerate(
        [(0,0), (0.001,0), (0.001,0.0001), (0,0.0001)])]
    for i, nodes in enumerate(([0,1],[2,3])):
        roads.append(dict(type="way", id=50+i, nodes=nodes, tags=dict(name="A", oneway="yes")))
    osm = Evidence(roads, [])
    assert "50 and 51" in osm.divided("0","3")
    assert not osm.divided("0","2")   # too far
    roads[-1]["tags"]["oneway"] = "-1"
    assert not Evidence(roads, []).divided("0","3")


def test_one_way_arrival():
    router, trip = toy({"s": (-100,0), "a": (100,0), "b": (100,20), "c": (0,20), "d": (0,100)},
                       [("s","a","A"), ("a","b","B"), ("b","c","A"), ("c","d","")], "llr")
    best = best_move(router, Candidates(router.net), trip, Counter())
    m, result = best
    assert m.skip_a == 100
    assert result[:2] == (200,18)
    assert split(router.net, trip, trip, best)[2][2] == 200
    router.close()


def test_only_visited_nodes_close_a_loop():
    from split import labels
    router, trip = toy({"s": (0,0), "a": (100,0), "b": (100,100)},
                       [("s","a","A"), ("a","b","A"), ("b","s","B")], "ll")
    # Partial first or last street. The car never crosses s twice.
    for start, end in [(20, trip[2]), (0,30)]:
        assert split(router.net, (trip[0],start,end), trip)[2][3] == 0
    assert labels(router.net, trip[0], -2, 0, trip[2], None) == [3,3,3]
    router.close()


def test_zero_credit_does_not_resplit_on_an_imaginary_road():
    router, trip = toy({"s": (0,0), "a": (0,100), "b": (100,25), "c": (100,0)},
                       [("s","a",""), ("a","b","A"), ("b","c","")], "rr")
    # A long high-speed street is quicker than the supplied route.
    # The gap saves against that street but ties the supplied distance.
    net = router.net
    gap = net.edges[1].length
    net.edges[1].speed = 2.5
    net.turns[1,2] = round(gap/2.5*1e6),0,"r"
    net.edges.append(Edge("3","a","b",300,10,"primary","3","A",net.edges[1].line))
    net.turns[0,3] = 10000000,0,"r"
    net.turns[3,2] = 30000000,0,"r"
    fast = [0,3,2], 0, 25
    router.close()
    router = Router(net, LIB)
    assert router.path(0,2) == fast[0]
    move = Move(0,2,"gap")
    result = reroute(router, fast, move)
    _, _, parts, credit, _ = split(net, trip, fast, (move,result))
    assert credit == pytest.approx(0)
    assert parts == pytest.approx([100,25,0,0,gap-100])
    router.close()


def test_wrong_direction_needs_more_than_a_time_saving():
    from moves import wrong_way, observed
    router, trip = toy({"s": (0,-100), "a": (0,0), "e": (100,0), "w": (-100,0)},
                       [("s","a",""), ("a","e","A"), ("e","a","A"), ("a","w","A")], "rts")
    m = Move(0,3,"turn",1)
    assert wrong_way(router.net,m,-1,0)
    assert not wrong_way(router.net,m,1,0)
    assert observed(router.net,trip[0],m)
    assert not observed(router.net,[0,3],m)
    router.close()


def test_nearby_oneways_do_not_explain_an_unrelated_gap():
    roads = [dict(type="node", id=i, lat=y, lon=x) for i,(x,y) in enumerate(
        [(0,0), (0.001,0), (0.001,0.0001), (0,0.0001)])]
    for i, nodes in enumerate(([0,1],[2,3])):
        roads.append(dict(type="way", id=50+i, nodes=nodes, tags=dict(name="A", oneway="yes")))
    osm = Evidence(roads, [])
    router, trip = toy({"a": (-100,0), "0": (0,0), "3": (0,10), "b": (100,10)},
                       [("a","0",""), ("0","3","B"), ("3","b","")], "lr")
    assert osm.divided("0","3")
    assert osm.classify(router.net.edges[0],router.net.edges[2])[0] == "UNKNOWN"
    router.close()


def test_source_geometry_and_direction():
    router, trip = toy({"a": (-100,0), "b": (0,0), "c": (0,20), "d": (-100,20)},
                       [("a","b","A"), ("b","c","B"), ("c","d","A")], "ll")
    a, _, b = router.net.edges
    roads = [dict(type="way", id=i, tags=dict(name="A",oneway="yes")) for i in (0,2)]
    osm = Evidence(roads, [])
    osm.lines = {"0": a.line, "2": b.line}
    m = Move(0,2,"gap")
    assert osm.confirm_pair(a,b,None,m)
    osm.lines["2"] = LineString([(0,200),(-100,200)])
    assert not osm.confirm_pair(a,b,None,m)
    osm.lines["2"] = LineString([(-100,20),(0,20)])
    assert not osm.confirm_pair(a,b,None,m)
    roads[1]["tags"]["oneway"] = "-1"
    assert osm.confirm_pair(a,b,None,m)
    router.close()


def test_alternative_is_the_nearest_piece_not_the_entire_way():
    from access import same_piece
    router, trip = toy({"s": (0,0), "a": (100,0), "b": (100,100)},
                       [("s","a",""), ("a","b",""), ("b","a","")], "rt")
    a, b, c = router.net.edges
    b.way = c.way = a.way
    assert not same_piece(a,b)
    assert same_piece(b,c)
    router.close()


def test_single_change_matches_explicit_graph():
    from scipy.sparse.csgraph import bellman_ford
    router, trip = toy({"s": (0,-80), "a": (0,0), "b": (100,0), "c": (100,20), "d": (-100,20)},
                       [("s","a",""), ("a","b","A"), ("b","c","B"), ("c","d","A")], "rll")
    before = router.graph.toarray()
    m, result = best_move(router, Candidates(router.net), trip, Counter())
    # Add exactly one arc. 8 seconds on the approach, 4 to cross,
    # then skip the first 10 seconds of the final street.
    changed = before.copy()
    changed[0,3] = 2_000_000
    saving = bellman_ford(before, indices=0)[3] - bellman_ford(changed, indices=0)[3]
    assert result[1] == saving/1e6
    assert (m.a, m.b) not in router.net.turns
    assert reroute(router, (trip[0], 0, 50), m) is None
    router.close()


def test_control_rejects_missing_and_changed_departures(tmp_path):
    from check import read_control
    out = tmp_path / "control.xml"
    out.write_text("<routes/>")
    with pytest.raises(ValueError, match="missing control"):
        read_control(out, {"x":[]}, None, {"x":"0"})
    out.write_text('<routes><vehicle id="x" depart="1"/></routes>')
    with pytest.raises(ValueError, match="departure"):
        read_control(out, {"x":[]}, None, {"x":"0"})


def test_ledger_rejects_balancing_wrong_labels():
    from audit import check_causes
    forged = {"MAPPED": 10, "OUR CHOICE": -10, "UNKNOWN": 100}
    with pytest.raises(ValueError, match="evidence"):
        check_causes(forged, "UNKNOWN", 20, 100)


def test_same_connection_counted_once_but_partial_join_is_distinct():
    from study import grouped
    moves = [Move(0,2,"gap"), Move(0,2,"cross",1), Move(0,2,"cross",1,skip_b=12)]
    info = {m:dict(cause="UNKNOWN", kind=m.kind, reason="unknown",
                   near="", way_near="", tags_near="") for m in moves}
    groups = grouped({m:(100,1,1,"car") for m in moves}, info)
    assert [g[0] for g in groups] == [200,100]
    assert groups[0][2] == 2
    assert groups[0][-1]["UNKNOWN_km"] == 0.2
