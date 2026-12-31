"""SOFTWARE TEST. All geometry, cars and light plans here are ASSUMED."""
import csv
import json
import runpy
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import journeys
import plans
from audit import audit
from engine import experiment
from shared import MICRO, checks, read, runfiles, write
from summary import crossings, report, verdict

# Use the same tiny net builder as the checks.
tiny = runpy.run_path(str(MICRO / "checks/tests/conftest.py"))
cases = json.loads(Path(__file__).with_name("cross.json").read_text())


def test_crossroads(tmp_path):
    net = tiny["cross_roads"](tmp_path, lanes=2)
    routes = tmp_path / "demand.xml"
    routes.write_text("""<routes>
        <vType id="small" length="4.4" sigma="0.35"/>
        <trip id="left" from="n_in" to="e_out" depart="1" type="small" departLane="best"/>
        <vehicle id="other" depart="3" departSpeed="max"><route edges="s_in n_out"/></vehicle>
        <vehicle id="late" depart="419"><route edges="n_in s_out"/></vehicle>
    </routes>""")
    out = tmp_path / "study"
    experiment(net, routes, "C", cases, out, 420)
    rows = list(csv.DictReader((out / "table.csv").open()))
    assert len(rows) == 18
    assert all(r["traffic lights"] == r["accounting"] == "PASS" for r in rows)
    assert all(int(r["entered"]) + int(r["outside"]) + int(r["no_route"]) == 3 for r in rows)
    results = (out / "report.md").read_text().split("Measurement |")[1].split("##")[0]
    assert results.count("CANNOT TELL") == 9
    assert all(r["overall"] != "PASS" for r in rows if r["variant"] == "ban")
    expected = {"left": ("1", "n_in", "e_out"), "other": ("3", "s_in", "n_out"),
                "late": ("419", "n_in", "s_out")}
    drivers = {}
    for case in cases:
        d = out / case["name"]
        cars, missing = read(d / "cars.xml"), read(d / "no-route.xml")
        assert cars.find("vType").attrib == read(routes).find("vType").attrib
        trips = journeys.manifest(cars, missing)
        assert {k: (v[0]["depart"], v[1], v[2]) for k, v in trips.items()} == expected
        assert trips["left"][0]["type"] == "small" and trips["left"][0]["departLane"] == "best"
        assert trips["other"][0]["departSpeed"] == "max"
        assert len(missing) == int(case["name"] == "ban")
        for seed in (42, 43, 44):
            folder = d / str(seed)
            used = runfiles.options_used(folder / "summary.xml")
            assert int(used["seed"]) == seed and used["time-to-teleport"] == "-1"
            actual = folder / "drivers.xml" if len(missing) else d / "cars.xml"
            assert Path(used["route-files"]).resolve() == actual
            assert Path(used["net-file"]).resolve() == d / "net.xml"
            for car in read(actual).findall("vehicle"):
                assert car.get("depart") == expected[car.get("id")][0]
                assert tuple(journeys.path(car)) == expected[car.get("id")][1:]
            for v in read(folder / "vehroutes.xml").findall("vehicle"):
                factor = v.attrib["speedFactor"]
                assert drivers.setdefault((seed, v.get("id")), factor) == factor
            info = read(folder / "tripinfo.xml").findall("tripinfo")
            elapsed = sum((float(t.get("arrival")) if float(t.get("arrival")) >= 0 else 420)
                          - int(expected[t.get("id")][0]) for t in info)
            row = next(r for r in rows if r["variant"] == case["name"] and int(r["seed"]) == seed)
            assert int(row["driving"]) >= 1
            assert float(row["mean_s"]) == pytest.approx(elapsed / len(cars.findall("vehicle")))

    for name, green in [("give_way", "g"), ("arrow", "G"), ("ban", None)]:
        network = checks.Net(out / name / "net.xml")
        left = [k for k in network.links if k["frm"] == "n_in" and k["to"] == "e_out"]
        if name == "ban":
            assert not left
            continue
        k, = left
        phase, = [p["state"] for p in network.programs[0]["phases"] if p["state"][k["li"]] in "Gg"]
        assert phase[k["li"]] == green
        if name == "arrow":
            assert set(phase.replace("G", "", 1)) == {"r"}
        else:
            assert any(network.foes(k, b) and network.yields(k, b) and phase[b["li"]] == "G"
                       for b in network.links)
    lane_net = checks.Net(out / "left_lane/net.xml")
    assert "n_in_1" in lane_net.lanes
    assert [k["to"] for k in lane_net.links if k["from_lane"] == "n_in_1"] == ["e_out"]
    for red in (0, 2):
        phases = checks.Net(out / f"red{red}/net.xml").programs[0]["phases"]
        assert sum(p["duration"] for p in phases) == 80
        assert [p["duration"] for p in phases if set(p["state"]) == {"r"}] == ([2, 2] if red else [])

    audit(out)
    evidence = out / "arrow/42/tripinfo.xml"
    original = evidence.read_bytes()
    # Keep SUMO's options comment intact while removing just one car.
    lines = original.splitlines(keepends=True)
    del lines[next(i for i, line in enumerate(lines) if b"<tripinfo id=" in line)]
    evidence.write_bytes(b"".join(lines))
    with pytest.raises(ValueError, match="accounting"):
        report(out)
    evidence.write_bytes(original)

    evidence = out / "arrow/42/vehroutes.xml"
    full = evidence.read_text()
    evidence.write_text(full[:full.index("<vehicle id=")] + full[full.index("</vehicle>") + 10:])
    with pytest.raises(ValueError, match="missing vehicle route"):
        report(out)
    evidence.write_text(full)

    # Keep the same endpoints but falsely claim this car had no alternative.
    evidence = out / "ban/no-route.xml"
    missing = read(evidence)
    missing[0][0].set("edges", "n_in w_out w_in e_out")
    write(missing, evidence)
    with pytest.raises(ValueError, match="unjustified no route"):
        journeys.verify(out / "scheduled.xml", out / "ban", cases[2])

    changed = read(out / "arrow/cars.xml")
    changed.find("vType").set("sigma", "0.5")
    write(changed, out / "arrow/cars.xml")
    with pytest.raises(ValueError, match="driver types"):
        journeys.verify(out / "scheduled.xml", out / "arrow")


def test_full_detour_and_no_route(tmp_path):
    net = tiny["cross_roads"](tmp_path)
    folder = tmp_path / "ban"
    folder.mkdir()
    plans.make(Path(net), "C", cases[2], folder)
    trips = tmp_path / "cars.xml"
    tiny["write_routes"](trips, [("x", 0, ["n_in", "e_out"])])
    source = journeys.prepare(trips, net, 100)
    journeys.assign(source, folder, cases[2], Path(net))
    assert read(folder / "no-route.xml")[0].get("id") == "x"
    assert read(folder / "cars.xml").find("vehicle") is None

    # Turn back at an outer end, on a larger net with the same centre.
    full = tmp_path / "full.xml"
    subprocess.run([runfiles.sumo_binary("netconvert"), "-n", tmp_path / "net.nod.xml",
                    "-e", tmp_path / "net.edg.xml", "--no-turnarounds.except-deadend",
                    "-o", full], check=True, capture_output=True)
    plans.make(full, "C", cases[2], folder)
    with pytest.raises(ValueError, match="local detour available"):
        journeys.verify(trips, folder, cases[2])
    journeys.assign(source, folder, cases[2], full)
    journeys.verify(trips, folder, cases[2])
    path = journeys.path(read(folder / "cars.xml")[0])
    assert path[0] == "n_in" and path[-1] == "e_out" and len(path) > 2
    assert ("n_in", "e_out") not in zip(path, path[1:])


def test_stop_on_conflict_or_invalid_change(tmp_path):
    net = Path(tiny["cross_roads"](tmp_path))
    root = read(net)
    phase = root.find("tlLogic/phase")
    phase.set("state", "G" * len(phase.get("state")))
    write(root, net)
    with pytest.raises(ValueError, match="priority|crossing|same-lane"):
        plans.make(net, "C", {"kind": "base"}, tmp_path)
    with pytest.raises(ValueError, match="same turns"):
        plans.make(net, "C", dict(cases[3], links=[]), tmp_path)
    with pytest.raises(ValueError, match="invalid timing"):
        plans.make(net, "C", dict(cases[4], all_red=1), tmp_path)


def test_rules():
    assert verdict([[1]*3, [1]*3]) == "ROBUST"
    assert verdict([[1, 3, 2], [4, 5, 5]]) == "SENSITIVE"
    assert verdict([[1, 3, 2], [3, 4, 5]]) == "CANNOT TELL"
    assert verdict([[0, 0, 0], [1, 0, 1]]) == "CANNOT TELL"
    assert verdict([[0]*3, [1]*3], False) == "CANNOT TELL"


def test_only_completed_crossings():
    car = ET.fromstring('<vehicle id="x"><route edges="a b c" exitTimes="1 5 -1"/></vehicle>')
    assert crossings(car, set()) == [("a", "b"), ("b", "c")]
    assert crossings(car, {"x"}) == [("a", "b")]


def test_reject_unrelated_route_or_lost_id(tmp_path):
    plans.make(Path(tiny["cross_roads"](tmp_path)), "C", cases[2], tmp_path)
    source = tmp_path / "scheduled.xml"
    tiny["write_routes"](source, [("x", 0, ["n_in", "s_out"]), ("y", 0, ["w_in", "e_out"])])
    write(ET.Element("routes"), tmp_path / "no-route.xml")
    changed = read(source)
    changed[0][0].set("edges", "n_in w_out w_in s_out")
    write(changed, tmp_path / "cars.xml")
    with pytest.raises(ValueError, match="unrelated reroute"):
        journeys.verify(source, tmp_path, cases[2])
    for attr, value in [("id", "new"), ("depart", "1"), ("departLane", "0")]:
        changed = read(source)
        changed[0].set(attr, value)
        write(changed, tmp_path / "cars.xml")
        with pytest.raises(ValueError, match="changed ids"):
            journeys.verify(source, tmp_path, cases[2])
    changed = read(source)
    changed.remove(changed[0])
    write(changed, tmp_path / "cars.xml")
    with pytest.raises(ValueError, match="changed ids"):
        journeys.verify(source, tmp_path, cases[2])
    write(read(source), tmp_path / "no-route.xml")
    write(ET.Element("routes"), tmp_path / "cars.xml")
    with pytest.raises(ValueError, match="unjustified"):
        journeys.verify(source, tmp_path, cases[2])


def test_every_path_blocked_and_cars_outside(tmp_path):
    net = tiny["cross_roads"](tmp_path)
    routes = tmp_path / "demand.xml"
    tiny["write_routes"](routes, [(str(i), 0, ["n_in", "e_out"]) for i in range(10)])
    out = tmp_path / "study"
    experiment(net, routes, "C", [cases[2], {"name": "original", "kind": "base"}], out, 3)
    audit(out)
    with open(out / "table.csv") as table:
        rows = list(csv.DictReader(table))
    assert len(rows) == 6
    for row in rows:
        if row["variant"] == "ban":
            assert row["no_route"] == "10" and row["overall"] == "NO RUN"
            assert not row["mean_s"] and not row["locked"]
        else:
            assert int(row["outside"]) > 0
            assert int(row["outside"]) + int(row["driving"]) == 10
            assert float(row["wait_s"]) >= int(row["outside"]) * 3
            assert float(row["mean_s"]) == 3


def test_unrelated_net_edit(tmp_path):
    net = Path(tiny["cross_roads"](tmp_path))
    root = read(net)
    road = root.find("edge[@id='s_in']")
    road[0].set("speed", "10")
    changed = tmp_path / "changed.xml"
    write(root, changed)
    with pytest.raises(ValueError, match="unrelated net"):
        plans.check_scope(net, changed, "C", "timing", {})
