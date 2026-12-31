"""SOFTWARE TESTS. Each pair uses the same ASSUMED trips and changes just the planted fault."""
import pytest

import run_checks
import runfiles
from conftest import build, cross_roads, flow, set_program, write_routes
from netfile import Net
from test_gridlock import big_junction


def circle(folder, faulty):
    path = big_junction(folder)
    # Plant the four noses just past the crossing points. Release the control early.
    cars = []
    for i, link in enumerate(Net(path).links):
        until = 500 if faulty else 60
        stop = f'<stop lane="{link["chain"][0]}" endPos="17" until="{until}"/>'
        cars.append((str(i), 0, [link["frm"], link["to"]], "", stop))
    return path, cars


def left_turn(folder, faulty):
    path = cross_roads(folder)
    net = Net(path)
    left = next(k["li"] for k in net.links if k["frm"] == "w_in" and k["to"] == "n_out")
    if faulty:
        # Only the turn stays red. The straight cars have green but cannot pass it.
        phases = [(p["duration"], p["state"][:left] + "r" + p["state"][left + 1:])
                  for p in net.programs[0]["phases"]]
        path = set_program(path, folder / "red.net.xml", "C", phases)
    return path, [("left", 0, ["w_in", "n_out"])] + [
        (f"through{i}", i * 10, ["w_in", "e_out"]) for i in range(1, 12)]


def merge(folder, faulty):
    nodes = {"a": (-180, 0), "b": (-150, -60), "m": (0, 0), "c": (150, 0)}
    edges = [("stream", "a", "m", 1, 'priority="2"'),
             ("branch", "b", "m", 1, 'priority="1"' if faulty else 'priority="3"'),
             ("out", "m", "c", 1)]
    path = build(folder, nodes, edges)
    cars = [(*car, 'departSpeed="max" type="platoon"') for car in flow("main", ["stream", "out"], 1800, 450)]
    cars += [("branch", 30, ["branch", "out"])]
    return path, cars


def short_road(folder, faulty):
    nodes = {"a": (-150, 4), "b": (-150, -4), "m": (0, 0), "n": (12, 0), "x": (160, -30), "y": (160, 30)}
    edges = [("p", "a", "m", 1), ("q", "b", "m", 1), ("mid", "m", "n", 2, 'length="4"'),
             ("x", "n", "x", 1), ("y", "n", "y", 1)]
    lane = 0 if faulty else 1
    path = build(folder, nodes, edges, [("p", "mid", 0, lane), ("q", "mid", 0, 1 - lane),
                                        ("mid", "x", 0, 0), ("mid", "y", 1, 0)])
    return path, [("a", 0, ["p", "mid", "y"]), ("b", 0, ["q", "mid", "x"])]


def greens(folder, faulty):
    nodes = {"C": (0, 0, 'type="traffic_light"'), "w": (-200, 0), "e": (200, 0),
             "s": (0, -200), "n": (0, 200)}
    edges = [("west", "w", "C", 1), ("east", "C", "e", 1),
             ("south", "s", "C", 1), ("north", "C", "n", 1)]
    path = build(folder, nodes, edges, [("west", "east", 0, 0), ("south", "north", 0, 0)])
    if faulty:
        path = set_program(path, folder / "both.net.xml", "C", [(30, "GG"), (3, "yy")])
    return path, [("w", 0, ["west", "east"]), ("s", 60, ["south", "north"])]


@pytest.mark.parametrize("make", [circle, left_turn, merge, short_road, greens])
@pytest.mark.parametrize("faulty", [True, False], ids=["fault", "control"])
def test_false_gridlock(tmp_path, make, faulty):
    path, cars = make(tmp_path, faulty)
    check_run(tmp_path, make, faulty, path, cars)


def check_run(tmp_path, make, faulty, path, cars, start=0):
    types = '<vType id="platoon" sigma="0" speedDev="0"/>' if make == merge else ""
    routes = write_routes(tmp_path / "routes.xml", cars, types)
    dirs = []
    for seed in (42, 43, 44):
        dirs.append(str(tmp_path / str(seed)))
        runfiles.simulate(dirs[-1], path, [routes], seed, start + 450)
        trips = runfiles.rows(runfiles.find(dirs[-1], "tripinfo.xml"), "tripinfo")
        arrivals = {trip.get("id"): float(trip.get("arrival")) for trip in trips}
        for car, depart, *_ in cars:
            if depart < start:
                assert 0 <= arrivals[car] < start, (seed, car, arrivals[car])
        if make in (left_turn, merge):
            leader = "left" if make == left_turn else "branch"
            assert (arrivals[leader] < 0) == faulty, (seed, arrivals[leader])
        assert runfiles.summary(dirs[-1])[-1]["teleports"] == 0
    net = Net(path)
    junctions = {k["junction"] for k in net.links}
    results = run_checks.run_all(net, [routes], dirs, junctions=junctions)
    overall = run_checks.overall(results)
    print(make.__name__, "fault" if faulty else "control", "start", start, "overall", overall)
    for turn in results[-1]["data"]["turns"]:
        if turn["scheduled"] >= 10:
            print(turn["turn"], turn["verdict"], turn["cars"])
    overlaps = [r for r in results if r["check"].startswith("overlaps")]
    for seed, r in zip((42, 43, 44), overlaps):
        if r["status"] != "PASS":
            print("overlaps", seed, r["status"])
    if not faulty:
        if not start and make in (left_turn, merge):
            assert all(r["status"] == "PASS" for r in results[:-1])
            assert results[-1]["status"] == "INCONCLUSIVE"
            unclear = [t for t in results[-1]["data"]["turns"] if t["status"] != "PASS"]
            assert len(unclear) == 1 and "no lasting queue" in unclear[0]["verdict"]
        else:
            assert all(r["status"] == "PASS" for r in results), [r["lines"] for r in results if r["status"] != "PASS"]
        if start:
            through = "w_in -> e_out" if make == left_turn else "stream -> out"
            turn = next(t for t in results[-1]["data"]["turns"] if t["turn"] == through)
            assert turn["verdict"] == "ABOVE FLOOR" and min(turn["cars"]) > 0
    else:
        assert overall == "FAIL"
    name = {circle: "gridlock", greens: "traffic lights"}.get(make, "stuck cars")
    checked = [r for r in results if r["check"].startswith(name)]
    assert len(checked) == (1 if make == greens else 3)
    for r in checked:
        assert r["status"] == ("FAIL" if faulty else "PASS"), r["lines"]
        if not faulty:
            continue
        if make == greens:
            assert any(f["kind"] == "crossing-straights" for f in r["data"]["found"])
        elif make == circle:
            ring = r["data"]["rings"][0]
            assert ring["kind"] == "junction" and ring["cars"] == 4
        else:
            group = r["data"]["groups"][0]
            if make == left_turn:
                assert group["cars"] == ["left"] and group["reason"] == "red"
                through = [v for v, depart, *_ in cars if depart >= start and v != "left"]
                assert group["queued"] == len(through) == 11
            elif make == merge:
                assert group["cars"] == ["branch"] and group["reason"] == "waits on a give-way"
            else:
                assert group["kind"] == "lane-swap lock" and group["cars"] == ["a", "b"]
