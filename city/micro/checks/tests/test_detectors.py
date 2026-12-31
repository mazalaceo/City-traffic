"""SOFTWARE TEST. Measure the first green on a busy ASSUMED approach."""
import xml.etree.ElementTree as ET

import pytest

import detectors
import runfiles
from conftest import build, flow, write_routes
from netfile import Net


def light(folder, missing):
    nodes = {"C": (0, 0, 'type="traffic_light"'), "w": (-100, 0), "e": (100, 0),
             "s": (0, -100), "n": (0, 100)}
    edges = [("west", "w", "C", 1), ("east", "C", "e", 1),
             ("south", "s", "C", 1), ("north", "C", "n", 1),
             ("right", "C", "s", 1), ("opp", "e", "C", 1), ("back", "C", "w", 1)]
    path = build(folder, nodes, edges, [("west", "east", 0, 0), ("south", "north", 0, 0),
                                        ("opp", "back", 0, 0), ("west", "right", 0, 0)])
    tree = ET.parse(path)
    program = tree.find("tlLogic")
    program.set("type", "actuated")
    links = Net(path).links
    index = next(k["li"] for k in links if k["to"] == "east")
    for phase in program.findall("phase"):
        program.remove(phase)
    # Split the shared west lane's two greens, or serve both at once.
    for exits in ({"east", "back"}, {"north"}):
        if ("north" in exits) == missing:
            exits.add("right")
        state = "".join("G" if k["to"] in exits else "r" for k in sorted(links, key=lambda k: k["li"]))
        ET.SubElement(program, "phase", duration="20", minDur="15", maxDur="35", state=state)
        ET.SubElement(program, "phase", duration="3", state=state.replace("G", "y"))
    tree.write(path)
    return path, index


@pytest.mark.parametrize("seed", [42, 43, 44])
@pytest.mark.parametrize("shared", [False, True])
def test_green_without_detector(tmp_path, seed, shared):
    cars = flow("w", ["west", "east"], 1800, 90)
    if shared:
        cars += flow("o", ["opp", "back"], 1800, 90)
    trips = write_routes(tmp_path / "trips.xml", cars)
    for missing in (True, False):
        folder = tmp_path / str(missing)
        folder.mkdir()
        path, index = light(folder, missing)
        runfiles.simulate(folder, path, [trips], seed, 90)
        states = [state["C"][index] for state in runfiles.light_states(folder).values()]
        start = states.index("G")
        seconds = states.index("y", start) - start
        print(f"seed={seed} shared={shared} warned={missing} green={seconds}s")
        log = (folder / "sumo.log").read_text()
        rows = detectors.affected(Net(path), log)
        assert rows == detectors.affected(Net(path), detectors.load_warnings(path))
        assert {r[3] for r in rows} == ({"right_0", "east_0"} if missing else set())
        if missing:
            assert ("C", index, "west_0", "east_0") in rows
        if missing and not shared:
            assert seconds == 15
        else:
            assert 15 < seconds <= 35


@pytest.mark.parametrize("secondary", [-1, 2])
def test_log_lists_every_connection_once_and_keeps_unmatched_numbers(secondary):
    from types import SimpleNamespace

    net = SimpleNamespace(links=[
        dict(tl="J", li=2, li2=secondary, from_lane="a_0", to_lane="left_0"),
        dict(tl="J", li=2, li2=3, from_lane="a_0", to_lane="right_0"),
    ])
    log = ("Warning: At actuated tlLogic 'J', linkIndex 2, 3,4 has no controlling detector.\n"
           "Warning: At actuated tlLogic 'J', actuated phase 7 has no controlling detector.\n")
    assert detectors.affected(net, log * 2) == [
        ("J", 2, "a_0", "left_0"), ("J", 2, "a_0", "right_0"),
        ("J", 3, "a_0", "right_0"), ("J", 4, "?", "?")]
