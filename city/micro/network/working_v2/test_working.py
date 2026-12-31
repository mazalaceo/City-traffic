"""Tests for the working map, on tiny made-up road maps (one test or more per quality gate).

    python3 -m pytest -q test_working.py
    WORKING_V2_BUILD=DIR python3 -m pytest -q test_working.py      # also check a finished city build
"""
import json
import os
import subprocess
import xml.etree.ElementTree as ET

import pytest

import common
import build
import gates
import lights
import loadtest
import loops
import questions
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


def test_very_short_piece_between_junctions(tmp_path):
    nodes = {"a": (0, 0), "b": (300, 0), "c": (310, 0), "d": (600, 0), "n": (300, 300), "s": (310, -300)}
    edges = [("ab", "a", "b", "M"), ("bc", "b", "c", "M"), ("cd", "c", "d", "M"), ("bn", "b", "n", "S"),
             ("cs", "c", "s", "S")]
    assert gates.short_pieces(read(tmp_path, nodes, tiny.two_way(edges))) == ["-bc", "bc"]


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
    report = {"net": path, "light check": {"lights the repair refused": {}}, "routing": {"no route": 0},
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


# ---- streets, lights, load test, questions ------------------------------------------
def test_missing_main_road_tags_are_marked_assumed():
    tags, note = build.main_tags({"highway": "trunk"})
    assert tags["lanes"] == "2" and tags["maxspeed"] == "60" and "ASSUMED" in note
    tags, note = build.main_tags({"highway": "motorway", "maxspeed": "90"})
    assert tags["oneway"] == "yes" and tags["lanes"] == "2" and "speed mapped 90" in note


def test_side_street_close_to_a_junction_joins_it():
    pos = {1: (106.9, 47.9), 2: (106.9001, 47.9), 3: (106.905, 47.9), 4: (106.91, 47.9)}     # 1-2: 7 m
    way = {"nodes": [1, 2, 3, 4]}
    assert build.near_junctions([way], pos, {1, 4}, {2, 3}) == {2: 1}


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


def test_confirmed_missing_light_is_planned_and_audited(tmp_path):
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
    assert [r for r in results if r["result"] == "FAIL"] == []
