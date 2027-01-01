"""Tests for the working map, on tiny made-up road maps (one test or more per quality gate).

    python3 -m pytest -q test_working.py
    WORKING_V2_BUILD=DIR python3 -m pytest -q test_working.py      # also check a finished city build
"""
import itertools
import json
import os
import subprocess
import xml.etree.ElementTree as ET

import pytest

import common
from common import KX, KY
import build
import cleanup
import control
import merge
import gates
import lights
import loadtest
import loops
import questions
import speed_patch
import speeds
import widen
import stable_ids
import sumolib
import tiny
from roadnet import Restrictions


def read(tmp_path, nodes, edges, **kw):
    tmp_path.mkdir(exist_ok=True)
    return sumolib.net.readNet(tiny.build(str(tmp_path), nodes, edges, **kw))


# a main street a - b - c - d with a side street at b
NODES = {"a": (0, 0), "b": (300, 0), "c": (600, 0), "d": (900, 0), "n": (300, 300)}
STREET = [("ab", "a", "b", "Main"), ("bc", "b", "c", "Main"), ("cd", "c", "d", "Main")]
SIDE = [("bn", "b", "n", "Side")]


def test_connected_part_and_one_way_traps(tmp_path):
    good = read(tmp_path / "good", NODES, tiny.two_way(STREET + SIDE))
    assert gates.connected(good)["share"] == 1.0 and gates.traps(good)["pieces"] == 0
    trap = read(tmp_path / "trap", NODES, tiny.two_way(STREET) + SIDE)     # one-way side street: no way out
    assert gates.connected(trap)["share"] < 1.0
    assert gates.traps(trap)["pieces"] == 1 and gates.traps(trap)["main road pieces"] == ["bn"]


def test_dead_end_on_a_main_road(tmp_path):
    net = read(tmp_path, NODES, tiny.two_way(STREET))
    assert gates.dead_ends(net) == ["-ab", "cd"]          # both ends of the line: turn round only


def test_missing_turn(tmp_path):
    edges = tiny.two_way(STREET + SIDE)
    all_turns = read(tmp_path / "all", NODES, edges)
    cut = read(tmp_path / "cut", NODES, edges, delete=[("ab", "bn")])
    assert "b" not in gates.missing_turns(all_turns, Restrictions())
    assert gates.missing_turns(cut, Restrictions())["b"] == [("ab", "bn")]


def test_new_scrap_on_a_main_road(tmp_path):
    long = {"a": (0, 0), "b": (300, 0), "c": (330, 0), "d": (600, 0), "n": (300, 300), "s": (330, -300)}
    edges = tiny.two_way([("ab", "a", "b", "M"), ("bc", "b", "c", "M"), ("cd", "c", "d", "M"),
                          ("bn", "b", "n", "S"), ("cs", "c", "s", "S")])
    bench = read(tmp_path / "old", long, edges)
    short = read(tmp_path / "new", dict(long, c=(308, 0), s=(308, -300)), edges)
    assert gates.new_scraps(bench, bench) == []
    assert gates.new_scraps(short, bench) == ["-bc", "bc"]         # both directions are scraps now
    assert gates.new_scraps(short, short) == []                    # not new if the benchmark has it too
    assert sum(gates.short_by_cause(short, bench).values()) == 2


def test_small_street_scraps_and_named_scraps(tmp_path):
    nodes = {"a": (0, 0), "b": (300, 0), "s": (300, 200), "t": (302, 200), "u": (300, 400)}
    edges = tiny.two_way([("ab", "a", "b", "M"), ("bs", "b", "s", "S"), ("st", "s", "t", "S"), ("tu", "t", "u", "S")])
    net = read(tmp_path, nodes, edges)                 # tiny makes every road primary: make the side ones small
    for e in net.getEdges():
        if e.getName() == "S":
            e._type = "highway.residential"
    assert cleanup.small_scraps(net) == ["-st", "st"]
    assert gates.split_named(net, ["ab"], []) == ([], ["ab"])
    lat, lon = gates.middle(net, "ab")
    named, left = gates.split_named(net, ["ab"], [(lat, lon, "why")])
    assert left == [] and named[0]["reason"] == "why"


# ---- the control for the load test -----------------------------------------------------
def test_control_takes_the_same_cars_and_old_ends(tmp_path):
    routes = tmp_path / "bench.xml"
    routes.write_text('<routes>\n<vehicle id="1" depart="5"><route edges="a b c"/></vehicle>\n'
                      '<vehicle id="2" depart="6"><route edges="c b"/></vehicle>\n</routes>\n')
    assert control.frozen_trips(str(routes), {"1"}) == [("1", "5", "a", "c")]
    assert control.frozen_trips(str(routes), {"1"}, {"c": ["c", "c~1"]}) == [("1", "5", "a", "c~1")]
    # a ramp piece the new map lacks: the exit ramp's is the last piece of its road, the entry ramp's the first
    cut = {"c": ["c", "c~1"], "d-AddedOffRampEdge": ["d-AddedOffRampEdge"]}
    assert control.new_name("c-AddedOffRampEdge", cut, end=False) == "c~1"
    assert control.new_name("c-AddedOnRampEdge", cut, end=True) == "c"
    assert control.new_name("d-AddedOffRampEdge", cut, end=False) == "d-AddedOffRampEdge"      # kept by the new map


def test_control_gate_allows_a_quarter_more():
    assert control.judge(125, 100)["result"] == "PASS" and control.judge(126, 100)["result"] == "FAIL"


def test_lost_turn_and_extra_piece_inside_a_junction(tmp_path):
    edges = tiny.two_way(STREET + SIDE)
    bench = read(tmp_path / "old", NODES, edges)
    found = {e.getID(): [e.getID()] for e in gates.car_edges(bench)}
    assert gates.lost_turns(bench, bench, found) == []
    cut = read(tmp_path / "cut", NODES, edges, delete=[("ab", "bn")])
    assert gates.lost_turns(bench, cut, found) == [("ab", "bn", "l")]
    # the junction is now drawn with a 40 m piece in the middle: the turn is still there
    nodes = dict(NODES, m=(340, 0))
    split = [e for e in STREET if e[0] != "bc"] + [("new", "b", "m", "Main"), ("bc", "m", "c", "Main")] + SIDE
    drawn = read(tmp_path / "split", nodes, tiny.two_way(split))
    assert [t for t in gates.lost_turns(bench, drawn, found) if t[2] != "t"] == []     # U-turns apart


def test_drive_across_a_scrap_that_has_no_new_name(tmp_path):
    """Old map: ab - 4 m scrap - bc, and a side street at the scrap's far end.  New map: the scrap is part of
    the junction.  Every drive is still there; when one is cut, the check must name it."""
    old_nodes = dict(NODES, s=(304, 0), n=(304, 300))
    old = [("ab", "a", "b", "Main"), ("scrap", "b", "s", "Main"), ("bc", "s", "c", "Main"), ("bn", "s", "n", "Side")]
    bench = read(tmp_path / "old", old_nodes, tiny.two_way(old))
    new = [("ab", "a", "b", "Main"), ("bc", "b", "c", "Main"), ("bn", "b", "n", "Side")]
    net = read(tmp_path / "new", NODES, tiny.two_way(new))
    found = {e.getID(): [e.getID()] for e in gates.car_edges(net)}
    missing = gates.unmapped(bench, net, found)
    assert missing == {"scrap", "-scrap"}
    assert gates.lost_across(bench, net, found, missing) == ([], [])
    cut = read(tmp_path / "cut", NODES, tiny.two_way(new), delete=[("ab", "bn")])
    lost, untested = gates.lost_across(bench, cut, found, missing)
    assert lost == [("ab", "bn", ("scrap",))] and untested == []


def test_a_slip_road_may_leave_before_the_last_piece(tmp_path):
    """Road ab is two pieces now, and the slip road leaves at the first one."""
    nodes = dict(NODES, s=(302, 2))
    old = [("ab", "a", "b", "Main"), ("slip", "b", "s", "Slip"), ("bn", "s", "n", "Side"), ("bc", "b", "c", "Main")]
    bench = read(tmp_path / "old", nodes, old)
    new = [("ab", "a", "m", "Main"), ("ab~1", "m", "b", "Main"), ("bn", "m", "n", "Side"), ("bc", "b", "c", "Main")]
    net = read(tmp_path / "new", dict(NODES, m=(290, 0)), new)
    found = {"ab": ["ab", "ab~1"], "bn": ["bn"], "bc": ["bc"]}
    assert gates.lost_across(bench, net, found, {"slip"}) == ([], [])


def test_old_names_come_back(tmp_path):
    bench = read(tmp_path / "old", NODES, tiny.two_way(STREET))
    nodes = dict(NODES, m=(150, 0), t=(150, 300))
    cut = [("x1", "a", "m", "Main"), ("x2", "m", "b", "Main")] + STREET[1:] + [("new", "m", "t", "Side")]
    path = tiny.build(str(tmp_path), nodes, tiny.two_way(cut))
    found = stable_ids.pieces(bench, sumolib.net.readNet(path))
    assert found["ab"] == ["x1", "x2"] and found["bc"] == ["bc"]
    names = stable_ids.new_names(found, [e.getID() for e in sumolib.net.readNet(path).getEdges()])
    stable_ids.rename(path, str(tmp_path / "named.net.xml"), names)
    net = sumolib.net.readNet(str(tmp_path / "named.net.xml"))
    assert net.hasEdge("ab") and net.hasEdge("ab~1") and not net.hasEdge("x1")
    assert stable_ids.expand(["ab", "bc"], found) == ["ab", "ab~1", "bc"]
    assert stable_ids.translate(net, ["ab", "bc", "cd"], found) == ["ab", "ab~1", "bc", "cd"]
    # an old road with no piece on the new map is passed over, if the next one is close
    assert stable_ids.translate(net, ["ab", "bc", "cd"], dict(found, bc=[])) == ["ab", "ab~1", "bc", "cd"]
    assert stable_ids.translate(net, ["cd", "ab"], found) is None


def test_no_full_speed_start_on_small_streets(tmp_path):
    net = read(tmp_path, NODES, tiny.two_way(STREET))
    trips = tmp_path / "trips.xml"
    trips.write_text('<trips>\n<trip id="1" from="ab" to="cd" departSpeed="max"/>\n</trips>\n')
    assert gates.fast_starts(net, str(trips)) == 0                  # "ab" is a main road
    net.getEdge("ab")._type = "highway.residential"
    assert gates.fast_starts(net, str(trips)) == 1


def test_routing_zone_and_geography_gates(tmp_path):
    net = read(tmp_path, NODES, tiny.two_way(STREET + SIDE))
    path = tiny.build(str(tmp_path), NODES, tiny.two_way(STREET + SIDE))
    (tmp_path / "trips.xml").write_text("<trips/>\n")
    geography = {end: {"new point outside its zone": 0} for end in ("start", "end")}
    report = {"net": path, "bench": path, "light check": {"lights the repair refused": {}}, "routing": {"no route": 0},
              "trip ends": {"trips": 5, "zone pairs that differ": 0, "geography": geography,
                            "starts before": {"different street pieces used": 1},
                            "starts after": {"different street pieces used": 3}}}
    found = {e.getID(): [e.getID()] for e in gates.car_edges(net)}
    args = (net, net, report, Restrictions(), Restrictions(), found, str(tmp_path / "trips.xml"))
    assert not [r for r in gates.all_gates(*args) if r["result"] == "FAIL"]
    report["routing"]["no route"] = 2
    report["trip ends"]["zone pairs that differ"] = 1
    geography["end"]["new point outside its zone"] = 4
    failed = {r["gate"] for r in gates.all_gates(*args) if r["result"] == "FAIL"}
    assert failed == {"every trip can be driven", "zone to zone totals unchanged",
                      "no trip end moved to another zone"}


def test_no_main_road_keeps_a_converter_default_speed(tmp_path):
    net = read(tmp_path, NODES, tiny.two_way(STREET + SIDE))
    for name, kind, kmh in (("ab", "primary", 100), ("bc", "tertiary", 80), ("cd", "primary", 100),
                            ("-ab", "primary_link", 80), ("-bc", "primary", 80), ("bn", "residential", 100)):
        net.getEdge(name)._type, net.getEdge(name)._speed = "highway." + kind, kmh / 3.6
    tags = {"cd": {"maxspeed": "60"}}                     # tagged: a different speed is listed, not failed
    bad, differs = speeds.check(net, tags)
    assert sorted(r["road"] for r in bad) == ["ab", "bc"]
    assert sorted(r["road"] for r in differs) == ["-cd", "cd"]     # both directions of that road
    assert speeds.check(net, {w: {"maxspeed": "80"} for w in ("ab", "bc", "cd")})[0] == []     # tags: allowed


def test_speed_rule_is_written_only_where_the_map_has_no_limit():
    ways = [{"id": i, "tags": t} for i, t in enumerate((
        {"highway": "primary"}, {"highway": "tertiary_link"}, {"highway": "primary_link"},
        {"highway": "secondary", "maxspeed": "40"}, {"highway": "residential"}))]
    assert [w["id"] for w in speeds.add_assumed(ways)] == [0, 1]
    assert [w["tags"].get("maxspeed") for w in ways] == ["60", "60", None, "40", None]
    assert speeds.way_of("-889548181#1-AddedOnRampEdge") == "889548181" and speeds.way_of("12#3") == "12"
    assert speeds.raw_names({"5": ["9#0", "9#1"]}) == {"5": "9#0", "5~1": "9#1"}


def test_speed_patch_changes_speeds_and_nothing_else(tmp_path):
    path = tiny.build(str(tmp_path), NODES, tiny.two_way(STREET + SIDE))
    fast = str(tmp_path / "fast.net.xml.gz")                        # as if the converter had filled in 100
    (tmp_path / "fast.edg.xml").write_text("<edges>" + "".join(
        f'<edge id="{e}" speed="27.78"/>' for e in ("ab", "-ab", "bc", "-bc", "cd", "-cd")) + "</edges>")
    speed_patch.converter(path, fast, "-e", str(tmp_path / "fast.edg.xml"))
    roads = tmp_path / "roads.json"
    roads.write_text(json.dumps({"elements": [{"type": "way", "id": w, "tags": {"highway": "primary"}}
                                              for w in ("ab", "bc", "cd", "bn")]}))
    out = str(tmp_path / "slow.net.xml.gz")
    report = speed_patch.patch(fast, str(roads), out)
    assert not any(report["differences that must be zero"].values())
    net = sumolib.net.readNet(out)
    assert round(net.getEdge("ab").getSpeed() * 3.6) == 60 and round(net.getEdge("bn").getSpeed() * 3.6) == 50


def test_reported_lanes_up_to_a_point_split_the_way(tmp_path):
    table = tmp_path / "lanes.csv"
    table.write_text("way,lanes,up_to_node,label,source,note\n7,3,12,REPORTED,a report,\n8,,,ASSUMED,,unknown\n")
    ways = [{"id": 7, "nodes": [10, 11, 12, 13], "tags": {"lanes": "2"}},
            {"id": 8, "nodes": [13, 14], "tags": {}}]
    pos = {n: (106.9, 47.9) for n in range(10, 15)}
    changes, report = [], {}
    out = build.reported_lanes(str(table), ways, pos, changes, report)
    assert [(w["id"], w["nodes"], w["tags"].get("lanes")) for w in out] == [
        (7, [10, 11, 12], "3"), (2000000000007, [12, 13], "2"), (8, [13, 14], None)]
    assert len(changes) == 1 and "2 -> 3 lanes" in changes[0]["reason"]
    assert build.reported_lanes(None, ways, pos, changes, report) is ways


def test_widen_adds_lanes_that_are_linked_and_keeps_the_turns(tmp_path):
    path = str(tmp_path / "tiny.net.xml.gz")
    speed_patch.converter(tiny.build(str(tmp_path), NODES, tiny.two_way(STREET + SIDE)), path)
    table, osm, out = tmp_path / "lanes.csv", tmp_path / "empty.osm.xml", str(tmp_path / "wide.net.xml.gz")
    table.write_text("way,lanes,up_to_node,label,source,note\nab,2,,REPORTED,a report,\nbc,2,,REPORTED,a report,\n")
    osm.write_text("<osm/>")
    report = widen.widen(path, str(table), {}, str(osm), out)
    net = sumolib.net.readNet(out)
    assert net.getEdge("ab").getLaneNumber() == 2 and net.getEdge("cd").getLaneNumber() == 1
    # the check names the two lanes that really do end: where the road narrows again at c, and at the dead
    # end a, where only the left lane turns back
    assert report["lanes of the widened roads that lead nowhere"] == ["-ab_0", "bc_1"]
    assert report["turns lost (road to road)"] == report["turns gained (road to road)"] == []
    assert all(net.getEdge("ab").getLane(k).getOutgoing() for k in (0, 1))


# ---- streets, lights, load test, questions ------------------------------------------
def test_missing_main_road_tags_are_marked_assumed():
    tags, note = build.main_tags({"highway": "trunk"})
    assert tags["lanes"] == "2" and tags["maxspeed"] == "60" and "ASSUMED" in note
    tags, note = build.main_tags({"highway": "motorway", "maxspeed": "90"})
    assert tags["oneway"] == "yes" and tags["lanes"] == "2" and "speed mapped 90" in note


# ---- joining street ends --------------------------------------------------------------
def on_a_line(*metres_along, sides=()):
    """A main road west-east with a point at each distance, and side streets hanging on some of them."""
    pos = {i: (106.9 + m / KX, 47.9) for i, m in enumerate(metres_along, 1)}
    main = {"id": 1, "nodes": list(pos), "tags": {"highway": "primary"}}
    streets = []
    for k, n in enumerate(sides):
        end = 100 + k
        pos[end] = (pos[n][0], 47.9 + (50 if k % 2 == 0 else -50) / KY)
        streets.append({"id": 10 + k, "nodes": [n, end], "tags": {"highway": "residential"}})
    return main, streets, pos


def run_merge(main, streets, pos, fixed=(), lit=()):
    return merge.merge([main] + streets, pos, set(fixed), set(lit), 25.0, itertools.count(1000))


def test_two_street_ends_close_together_become_one_junction():
    main, streets, pos = on_a_line(0, 100, 110, 200, 300, sides=(2, 3, 4))      # 10 m apart, then 90 m
    moves, attach = run_merge(main, streets, pos, fixed={1, 5})
    assert [w["nodes"][0] for w in streets] == [2, 2, 4] and attach == [2, 4]
    assert len(moves) == 1 and main["nodes"] == [1, 2, 3, 4, 5]                 # no road or street lost


def test_street_end_close_to_a_junction_joins_it():
    main, streets, pos = on_a_line(0, 7, 300, sides=(2,))
    run_merge(main, streets, pos, fixed={1, 3})
    assert streets[0]["nodes"][0] == 1


def test_street_end_is_moved_away_from_a_light_not_added_to_it():
    main, streets, pos = on_a_line(0, 7, 300, sides=(2,))
    run_merge(main, streets, pos, fixed={1, 3}, lit={1})
    new = streets[0]["nodes"][0]
    assert new not in (1, 2) and abs(merge.metres(pos, 1, new) - 25) < 0.1 and new in main["nodes"]


def test_no_joining_over_a_bridge_or_past_a_junction():
    main, streets, pos = on_a_line(0, 100, 110, 300, sides=(2, 3))
    bridge = {"id": 2, "nodes": main["nodes"][1:3], "tags": {"highway": "primary", "bridge": "yes"}}
    before, after = dict(main, nodes=main["nodes"][:2]), dict(main, nodes=main["nodes"][2:])
    merge.merge([before, bridge, after] + streets, pos, {1, 4}, set(), 25.0, itertools.count(1000))
    assert [w["nodes"][0] for w in streets] == [2, 3]
    main, streets, pos = on_a_line(0, 100, 110, 120, 300, sides=(2, 4))         # point 3 is a junction
    run_merge(main, streets, pos, fixed={1, 3, 5})
    assert [w["nodes"][0] for w in streets] == [3, 3]                           # both join it, from each side


def test_added_road_on_top_of_an_old_one_is_cut_out():
    main, _, pos = on_a_line(0, 100, 200)
    pos.update({11: (pos[2][0], 47.9), 12: (pos[3][0], 47.9), 13: (pos[3][0], 47.9 + 100 / KY)})
    added = {"id": 9, "nodes": [11, 12, 13], "tags": {"highway": "trunk"}}      # first stretch is a copy
    out, cut = merge.without_doubles([added], [main], pos)
    assert [w["nodes"] for w in out] == [[12, 13]] and abs(cut - 100) < 1


# ---- clean-up after conversion ---------------------------------------------------------
def test_lane_path_is_added_where_a_short_road_forces_a_change():
    turns = {("a", "s"): [(0, 1)], ("s", "b"): [(0, 0)]}             # arrive in lane 1, must leave from lane 0
    assert cleanup.paths_to_add(turns, ["a", "s", "b"]) == [("a", "s", 0, 0)]
    turns = {("a", "s"): [(0, 0)], ("s", "b"): [(0, 0)]}
    assert cleanup.paths_to_add(turns, ["a", "s", "b"]) == []
    # two short roads: the path is added at both junctions, ending on the same lane
    turns = {("a", "s"): [(0, 0)], ("s", "t"): [(0, 0)], ("t", "b"): [(1, 0)]}
    assert cleanup.paths_to_add(turns, ["a", "s", "t", "b"]) == [("s", "t", 0, 1)]


def test_road_listed_for_the_converter_keeps_all_its_paths(tmp_path):
    path = str(tmp_path / "c.con.xml")
    cleanup.write_connections(path, {"a": {("s", 0, 0), ("x", 0, 0)}})
    assert [(c.get("to"), c.get("fromLane")) for c in ET.parse(path).getroot()] == [("s", "0"), ("x", "0")]


def test_converter_instructions_for_lights(tmp_path):
    path = str(tmp_path / "j.xml")
    build.joins_file(path, {"cluster_1_2": ["1", "2"]}, {"cluster_1_2": "both", "3": "both", "4": None})
    items = list(ET.parse(path).getroot())
    assert items[0].attrib == {"nodes": "1 2", "type": "traffic_light", "tl": "both"}
    assert [i.get("id") for i in items[1:]] == ["3", "4"] and items[2].get("tl") is None


def geo_net(tmp_path, name, lit=()):
    """A crossroads with real-world positions near the city centre."""
    nodes = {"w": (106.900, 47.900), "m": (106.905, 47.900), "e": (106.910, 47.900), "n": (106.905, 47.903)}
    nod = "".join(f'<node id="{i}" x="{x}" y="{y}"' + (' type="traffic_light"' if i in lit else "") + "/>"
                  for i, (x, y) in nodes.items())
    edg = "".join(f'<edge id="{a}{b}" from="{a}" to="{b}"/>'
                  for a, b in [("w", "m"), ("m", "e"), ("n", "m"), ("m", "w"), ("e", "m"), ("m", "n")])
    (tmp_path / "n.nod.xml").write_text(f"<nodes>{nod}</nodes>")
    (tmp_path / "e.edg.xml").write_text(f"<edges>{edg}</edges>")
    out = str(tmp_path / name)
    subprocess.run([common.SUMO_HOME + "/bin/netconvert", "-n", str(tmp_path / "n.nod.xml"), "-e",
                    str(tmp_path / "e.edg.xml"), "-o", out, "--proj.utm"], check=True, capture_output=True,
                   env=dict(os.environ, SUMO_HOME=common.SUMO_HOME))
    return sumolib.net.readNet(out)


def test_confirmed_missing_light_is_planned_and_audited(tmp_path, monkeypatch):
    monkeypatch.setattr(lights, "EXTRA", [])              # the real extra place is not on this tiny map
    (tmp_path / "signals37_v2.csv").write_text(
        "id,lat,lon,streets,verdict,evidence,source_date,common_name_mn\n"
        "m,47.900,106.905,X,CONFIRMED signal,a report,2023,Cross\n")
    dark, lit = geo_net(tmp_path, "dark.net.xml"), geo_net(tmp_path, "lit.net.xml", lit=("m",))
    assert lights.plan(dark, str(tmp_path)) == {"m": None}
    assert lights.plan(lit, str(tmp_path)) == {}
    added, gone = lights.compare_lights(dark, lit, planned={"m": None})
    assert added == {} and gone == {}
    added, _ = lights.compare_lights(dark, lit)
    assert list(added) == ["m"]                              # a new light nobody asked for is reported
    group = lambda net, bench, *a: [r["group"] for r in lights.audit(net, bench, str(tmp_path), *a, [], {})]
    assert group(lit, dark, [], []) == ["confirmed, was missing, added"]
    assert group(lit, lit, [], []) == ["confirmed, already in the map"]
    assert group(dark, dark, [], []) == ["confirmed, missing, could not be added"]
    (tmp_path / "signals37_v2.csv").write_text("id,lat,lon,streets,verdict,evidence,source_date\n")
    assert group(lit, lit, [(47.9, 106.905)], []) == [
        "in the map, no document: OpenStreetMap marks a signal there (MAPPED)"]
    assert "no evidence of a car signal" in group(lit, lit, [], [(47.9, 106.905)])[0]
    assert group(lit, lit, [], []) == ["in the map, no evidence"]


def test_load_test_sample_log_and_places(tmp_path):
    routes = tmp_path / "r.xml"
    routes.write_text("<routes>\n" + "".join(f'    <vehicle id="{k}" depart="0">\n        <route edges="ab"/>\n'
                                             "    </vehicle>\n" for k in range(100)) + "</routes>\n")
    assert loadtest.sample(str(routes), str(tmp_path / "s.xml")) == 10
    log = tmp_path / "sumo.log"
    log.write_text("Warning: Teleporting vehicle '1'; waited too long (yield), lane='ab_0', time=400.00.\n"
                   "Warning: Teleporting vehicle '2'; waited too long (wrong lane), lane='ab_0', time=401.00.\n"
                   "Warning: Teleporting vehicle '3'; waited too long (wrong lane), lane='ab_0', time=402.00.\n")
    jumps, crashes = loadtest.read_log(str(log))
    assert [j[1] for j in jumps] == ["yield", "wrong lane", "wrong lane"] and crashes == 0
    net = geo_net(tmp_path, "g.net.xml")
    rows, count = loadtest.worst_places(net, [("1", "jam", "wm_0"), ("2", "jam", "wm_0")], [])
    assert count == 1 and rows[0]["cars teleported"] == 2 and rows[0]["cause guess"] == "unknown"


def test_leave_and_come_back_loop_is_taken_out(tmp_path):
    # main road a - b - c - d with a side way b - m - c that bulges out (slower than staying on the road)
    nodes = {"a": (0, 0), "b": (300, 0), "c": (360, 0), "d": (660, 0), "m": (330, 80)}
    edges = [("ab", "a", "b", "Main"), ("bc", "b", "c", "Main"), ("cd", "c", "d", "Main"),
             ("bm", "b", "m", "Slip"), ("mc", "m", "c", "Slip")]
    path = tiny.build(str(tmp_path), nodes, edges)
    routes = tmp_path / "r.xml"
    routes.write_text('<routes>\n<vehicle id="1"><route edges="ab bm mc cd"/></vehicle>\n'
                      '<vehicle id="2"><route edges="ab bm"/></vehicle>\n</routes>\n')
    changed, detours, shortcuts = loops.clean_file(loops.RoadNet(path), str(routes), str(routes))
    assert changed == 1 and detours == {("ab", "cd"): 1} and not shortcuts
    text = routes.read_text()
    assert 'edges="ab bc cd"' in text and 'edges="ab bm"' in text       # start, end and number unchanged
    # a side way that is quicker than the road is a real shortcut: counted, not removed
    net = loops.RoadNet(path)
    net.time["bc"] = 99.0
    assert loops.remove(net, ["ab", "bm", "mc", "cd"], {}) == (["ab", "bm", "mc", "cd"], [], [("ab", "cd")])


def test_questions_close_together_become_one_row():
    a = questions.ask("A", 47.9, 106.9, "Light here?", 100, "x", "one")
    b = questions.ask("", 47.9001, 106.9, "Turn here?", 500, "x", "two")
    c = questions.ask("C", 47.91, 106.9, "Gate open?", 5, "x", "three")
    rows = questions.merge([a, b, c])
    assert [r["trips"] for r in rows] == [500, 5]
    assert rows[0]["question"] == "Turn here? ALSO: Light here?" and rows[0]["place"] == "A"


# ---- the finished city build -----------------------------------------------------------
@pytest.mark.skipif(not os.environ.get("WORKING_V2_BUILD"), reason="set WORKING_V2_BUILD=DIR to check a city build")
def test_city_build_passes_every_gate():
    with open(os.path.join(os.environ["WORKING_V2_BUILD"], "gates.json"), encoding="utf-8") as f:
        results = json.load(f)
    assert len(results) >= 15
    assert [r for r in results if r["result"] in ("FAIL", "INCONCLUSIVE")] == []


@pytest.mark.parametrize("seed,end,record", [(42, 150, False), (7, 1, False), (43, 320, True)])
def test_real_control(tmp_path, seed, end, record):
    """SOFTWARE TEST. Two due together, one waiting outside after the first step."""
    net = tiny.build(str(tmp_path), NODES, STREET)
    routes = tmp_path / "all.xml"
    routes.write_text('<routes>' + ''.join(
        f'<vehicle id="{i}" depart="0"><route edges="ab bc cd"/></vehicle>' for i in range(2)) + '</routes>')
    sample, ref = tmp_path / "sample", tmp_path / "control"
    loadtest.main(["--net", net, "--routes", str(routes), "--share", "1", "--out", str(sample),
                   "--seed", str(seed), "--end", str(end)] + (["--stuck"] if record else []))
    assert control.main(["--test", str(sample), "--bench-net", net, "--bench-trips", str(routes),
                         "--out", str(ref)]) == 0
    result = json.loads((ref / "control.json").read_text())
    assert result["gate"]["result"] == "PASS"
    assert result["trips routed"] == result["trips wanted"] == 2
    assert result["recorded"] == record and result["seed"] == seed
    report = json.loads((sample / "loadtest.json").read_text())
    assert report["vehicles"]["waiting"] == (1 if end == 1 else 0)
    assert report["teleports"] == report["cars teleported"] == 0
    assert result["cars teleported"] == result["teleports"] == 0
    if end == 1:
        assert result["still running"] == 1


@pytest.mark.parametrize("seed", [42, 7, 43])
def test_actual_lift(tmp_path, seed):
    """SOFTWARE TEST. Keep a car waiting for longer than the normal lift time."""
    geo_net(tmp_path, "lit.xml", lit=("m",))
    net = tmp_path / "lit.xml"
    tree = ET.parse(net)
    plan = tree.find("tlLogic")
    first = plan.find("phase")
    first.set("duration", "500")
    first.set("state", "r" * len(first.get("state")))
    tree.write(net)
    routes = tmp_path / "r.xml"
    routes.write_text('<routes><vehicle id="v" depart="0"><route edges="wm me"/></vehicle></routes>')
    sample, ref = tmp_path / "sample", tmp_path / "ref"
    loadtest.main(["--net", str(net), "--routes", str(routes), "--out", str(sample), "--share", "1",
                   "--seed", str(seed), "--end", "450"])
    assert control.main(["--test", str(sample), "--bench-net", str(net), "--bench-trips", str(routes),
                         "--out", str(ref)]) == 0
    result = json.loads((ref / "control.json").read_text())
    assert result["gate"]["result"] == "PASS"
    assert result["cars teleported"] == result["teleports"] == result["gate"]["new map events"] == 1


def test_light_count_requires_confirmation_list(tmp_path, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(lights, "EXTRA", [])
    net = geo_net(tmp_path, "lit.xml", lit=("m",))
    roads = tmp_path / "roads.json"
    roads.write_text('{"elements":[]}')
    args = SimpleNamespace(out=tmp_path, evidence=tmp_path, roads=roads)
    report = {}
    key = "confirmed, missing, could not be added"
    build.light_audit(args, net, net, {}, [], [], report)
    assert key not in report["light audit"]
    (tmp_path / "signals37_v2.csv").write_text(
        "id,lat,lon,streets,verdict,evidence,source_date,common_name_mn\n"
        "m,47.900,106.905,X,CONFIRMED signal,a report,2023,Cross\n")
    build.light_audit(args, net, net, {}, [], [], report)
    assert report["light audit"][key] == 0


@pytest.mark.parametrize("case", ["milliseconds", "swapped", "future", "overlap"])
def test_control_evidence(tmp_path, case):
    """SOFTWARE TEST. Both IDs exist in the frozen file, even after substitution."""
    net = tiny.build(str(tmp_path), NODES, STREET)
    routes = tmp_path / "routes.xml"
    depart = "1.234" if case == "milliseconds" else "0"
    second = "600" if case == "future" else "2"
    routes.write_text(f'<routes><vehicle id="a" depart="{depart}"><route edges="ab bc cd"/></vehicle>'
                      f'<vehicle id="b" depart="{second}"><route edges="ab bc cd"/></vehicle></routes>')
    sample = tmp_path / "run"
    ref = sample if case == "overlap" else tmp_path / "ref"
    share = "0.5" if case == "swapped" else "1"
    loadtest.main(["--net", net, "--routes", str(routes), "--share", share, "--out", str(sample),
                   "--seed", "42", "--end", "120"])
    if case == "swapped":
        xml = sample / "sample.rou.xml"
        assert loadtest.departures(xml) == {"a": 0}
        xml.write_text('<routes><vehicle id="b" depart="2"><route edges="ab bc cd"/></vehicle></routes>')
    status = control.main(["--test", str(sample), "--bench-net", net, "--bench-trips", str(routes),
                           "--out", str(ref)])
    gate = json.loads((ref / "control.json").read_text())["gate"]
    if case in ("swapped", "overlap"):
        assert status != 0 and gate["result"] == "INCONCLUSIVE"
        assert ("sample file" if case == "swapped" else "separate control") in gate["reason"]
    elif case == "future":
        assert status != 0 and "before all selected trips" in gate["reason"]
    else:
        assert status == 0 and gate["result"] == "PASS"
