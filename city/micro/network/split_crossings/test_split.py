"""Small hand-made maps for pairs.py and drawings.py.  Run: python3 -m pytest -q test_split.py"""
import csv
import json
import math
import subprocess
import sys
import types
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "working_v2"))
import drawings
import geometry
import pairs

# metres: two roadways 10 m apart, a small street across both, and a turn-back link at the east end
POINTS = {10001: (-150, 0), 10002: (0, 0), 10003: (150, 0), 10004: (150, 10), 10005: (0, 10), 10006: (-150, 10),
          10007: (0, -80), 10008: (0, 90)}
EAST, WEST, CROSS, LINK = [10001, 10002, 10003], [10004, 10005, 10006], [10007, 10002, 10005, 10008], [10003, 10004]
MAIN = {"highway": "primary", "oneway": "yes", "lanes": "3", "name": "main"}
SMALL = {"highway": "residential", "name": "small"}


def lonlat(x, y):
    return 106.9 + x / (111320 * math.cos(math.radians(47.9))), 47.9 + y / 111132


def build(folder, ways, lit=()):
    """A map made from a tiny OpenStreetMap file, and every input pairs.py asks for."""
    used = {n for points, _ in ways.values() for n in points}
    text = ["<osm version='0.6'>"]
    for n in sorted(used):
        lon, lat = lonlat(*POINTS[n])
        light = "<tag k='highway' v='traffic_signals'/>" if n in lit else ""
        text.append(f"<node id='{n}' lat='{lat:.7f}' lon='{lon:.7f}'>{light}</node>")
    for w, (points, tags) in ways.items():
        text.append(f"<way id='{w}'>" + "".join(f"<nd ref='{n}'/>" for n in points)
                    + "".join(f"<tag k='{k}' v='{v}'/>" for k, v in tags.items()) + "</way>")
    osm = folder / "map.osm.xml"
    osm.write_text("\n".join(text) + "</osm>")
    net = folder / "net.net.xml"
    subprocess.run([drawings.SUMO("netconvert"), "--osm-files", str(osm), "-o", str(net), "--proj.utm",
                    "--output.street-names"], check=True, capture_output=True)
    (folder / "old_to_new.json").write_text("{}")
    (folder / "relations.json").write_text(json.dumps({"elements": []}))
    (folder / "roads.json").write_text(json.dumps(
        {"elements": [{"type": "way", "id": w, "tags": tags} for w, (_, tags) in ways.items()]}))
    (folder / "changes.csv").write_text("what,way,source\n")
    (folder / "routes.rou.xml").write_text("<routes/>")
    (folder / "trips.xml").write_text("<routes/>")
    return net


def listed(folder, net):
    args = types.SimpleNamespace(net=str(net), frozen=str(net), routes=str(folder / "routes.rou.xml"),
                                 trips=str(folder / "trips.xml"), old_to_new=str(folder / "old_to_new.json"),
                                 osm=str(folder / "map.osm.xml"), relations=str(folder / "relations.json"),
                                 extract=str(folder / "roads.json"), changes=str(folder / "changes.csv"))
    return pairs.listing(args)


DIVIDED = {1: (EAST, MAIN), 2: (WEST, MAIN), 3: (CROSS, SMALL), 4: (LINK, SMALL)}


def table(folder, rows):
    path = folder / "pairs.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


def test_the_cut_crossing_is_found(tmp_path):
    rows, _ = listed(tmp_path, build(tmp_path, DIVIDED))
    assert [(r["junction_a"], r["junction_b"]) for r in rows] == [("10002", "10005")]
    r = rows[0]
    assert r["has_light"] == "no" and r["evidence"] == "one mapped way through both roadways"
    assert r["lanes_a"] == r["lanes_b"] == 3 and r["straight_free_m"] < 1 and r["room"] == "no room"


def test_a_pair_with_a_light_is_listed_but_left_alone(tmp_path):
    rows, _ = listed(tmp_path, build(tmp_path, DIVIDED, lit=(10002,)))
    assert [r["has_light"] for r in rows] == ["yes"] and rows[0]["drawn_m"] == ""
    path = table(tmp_path, rows)
    assert drawings.chosen(path) == []
    with pytest.raises(ValueError, match="light is left alone"):
        drawings.chosen(path, ["10002:10005"])


def test_an_undivided_crossroads_is_not_listed(tmp_path):
    two_way = {"highway": "primary", "lanes": "6", "name": "main"}
    net = build(tmp_path, {1: (EAST, two_way), 2: (WEST, two_way), 3: (CROSS, SMALL)})
    rows_and_counts = {}
    try:
        rows_and_counts = listed(tmp_path, net)[1]
    except IndexError:                                   # no pair at all: nothing to measure
        pass
    import sumolib
    road = sumolib.net.readNet(str(net))
    pieces = pairs.short_pieces(road)
    assert pieces, "the test needs a short piece"
    assert all(pairs.classify(road, *k, v)[0] != "pair" for k, v in pieces.items())


def cars(folder, routes):
    path = folder / "cars.xml"
    path.write_text("<routes>" + "".join(f"<vehicle id='c{k}' depart='{k}'><route edges='{r}'/></vehicle>"
                                         for k, r in enumerate(routes)) + "</routes>")
    return path


def test_drawings_change_only_the_crossing_and_lose_no_trip(tmp_path):
    net = build(tmp_path, DIVIDED)
    rows, _ = listed(tmp_path, net)
    rows = [{k: str(v) for k, v in r.items()} for r in rows]
    pieces = drawings.pieces_of(rows)
    assert pieces == {"3#1", "-3#1"}
    drawings.draw(net, tmp_path / "same.net.xml", rows, "same")
    for kind in ("joined", "closed"):
        out = tmp_path / f"{kind}.net.xml"
        drawings.draw(net, out, rows, kind)
        assert drawings.elsewhere(tmp_path / "same.net.xml", out, rows, kind) == []
        # one car straight across, one from the east-bound road into the far side street
        drawings.new_cars(cars(tmp_path, ["3#0 3#1 3#2", "1#0 3#1 3#2"]), out, rows, kind,
                          tmp_path / f"{kind}.cars.xml")
        new = ET.parse(tmp_path / f"{kind}.cars.xml").getroot().findall("vehicle")
        routes = [v.find("route").get("edges").split() for v in new]
        assert len(routes) == 2 and all(not set(r) & pieces for r in routes)
        assert [(r[0], r[-1]) for r in routes] == [("3#0", "3#2"), ("1#0", "3#2")]
        if kind == "closed":
            assert "4" in routes[0] or "-4" in routes[0], "it must turn back at the east end"
    # the check does see a change far from the crossing
    tree = ET.parse(tmp_path / "joined.net.xml")
    tree.getroot().find("edge[@id='1#0']/lane").set("speed", "1.00")
    tree.write(tmp_path / "spoilt.net.xml")
    assert drawings.elsewhere(tmp_path / "same.net.xml", tmp_path / "spoilt.net.xml", rows, "joined")
    with pytest.raises(ValueError, match="trip lost"):
        drawings.new_cars(cars(tmp_path, ["3#0 3#1"]), tmp_path / "closed.net.xml", rows, "closed",
                          tmp_path / "x.xml")


def test_a_closed_crossing_with_no_way_round_stops(tmp_path):
    net = build(tmp_path, {1: (EAST, MAIN), 2: (WEST, MAIN), 3: (CROSS, SMALL)})
    rows, _ = listed(tmp_path, net)
    rows = [{k: str(v) for k, v in r.items()} for r in rows]
    drawings.draw(net, tmp_path / "closed.net.xml", rows, "closed")
    with pytest.raises(ValueError, match="trips lost"):
        drawings.new_cars(cars(tmp_path, ["3#0 3#1 3#2"]), tmp_path / "closed.net.xml", rows, "closed",
                          tmp_path / "x.xml")


def test_pairs_that_share_a_junction_become_one_join():
    rows = [{"junction_a": a, "junction_b": b} for a, b in (("1", "2"), ("7", "8"), ("2", "3"))]
    assert drawings.clusters(rows) == [["7", "8"], ["1", "2", "3"]]


def test_both_limits_must_hold_for_room():
    assert geometry.verdict(9.5, 10.7) == "room"
    assert geometry.verdict(6.1, 4.0) == geometry.verdict(4.1, 7.0) == "no room"
    assert geometry.much_longer(6.4, 13.1) and not geometry.much_longer(9.5, 10.7)
