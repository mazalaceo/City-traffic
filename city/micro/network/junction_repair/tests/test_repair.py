"""Tests on a small made-up crossroads (no city files needed).  Run:  python3 -m pytest tests -q

The made-up street mimics a fault found in the city map: the northbound and southbound halves of a
wide avenue are drawn 11.5 m apart, but with 6 and 2 lanes their strips need almost 13 m.
"""
import math
import os
import subprocess
import sys

import pytest
import sumolib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import build          # noqa: E402
import carriageway    # noqa: E402
import compare        # noqa: E402
import repair         # noqa: E402
import waiting        # noqa: E402

LAT, LON = 47.9, 106.9


def osm_text():
    """Two one-way carriageways (west: southbound, east: northbound) crossing a two-way street."""
    def node(i, x, y):
        return f'<node id="{i}" lat="{LAT + y / 111200:.7f}" lon="{LON + x / 74700:.7f}"/>'

    def way(i, refs, lanes, oneway):
        nd = "".join(f'<nd ref="{r}"/>' for r in refs)
        return (f'<way id="{i}">{nd}<tag k="highway" v="primary"/><tag k="lanes" v="{lanes}"/>'
                f'<tag k="oneway" v="{oneway}"/></way>')

    x = 5.75  # half the distance between the two carriageways
    nodes = [node(1, -x, 200), node(2, -x, 0), node(3, -x, -200), node(4, x, -200), node(5, x, 0),
             node(6, x, 200), node(7, -200, 0), node(8, 200, 0)]
    ways = [way(11, [1, 2], 2, "yes"), way(12, [2, 3], 3, "yes"), way(13, [4, 5], 3, "yes"),
            way(14, [5, 6], 6, "yes"), way(15, [7, 2], 4, "no"), way(16, [2, 5], 4, "no"), way(17, [5, 8], 4, "no")]
    return '<?xml version="1.0"?><osm version="0.6">' + "".join(nodes + ways) + "</osm>"


@pytest.fixture(scope="module")
def street(tmp_path_factory):
    """Build the made-up crossroads the same way the city net is built."""
    d = tmp_path_factory.mktemp("street")
    osm, net = d / "s.osm.xml", d / "s.net.xml"
    osm.write_text(osm_text())
    subprocess.run([build.NETCONVERT, "--osm-files", str(osm), "--output-file", str(net), "--proj.utm",
                    "--geometry.remove", "--no-turnarounds.except-deadend"],
                   check=True, capture_output=True)
    return dict(dir=d, osm=osm, net=net, nodes=["2", "5"])


def overlaps_at_the_crossroads(path, street):
    net = sumolib.net.readNet(str(path))
    return carriageway.overlaps(net, nodes=[net.getNode(n) for n in street["nodes"]])


@pytest.fixture(scope="module")
def fixed(street):
    out = street["dir"] / "fixed.net.xml"
    result = repair.repair(str(street["net"]), str(street["osm"]), str(out),
                           [dict(name="t", nodes=street["nodes"], separate=True, wait=False)])
    return dict(out=out, result=result)


def test_the_fault_is_found(street):
    found = overlaps_at_the_crossroads(street["net"], street)
    assert found and found[0][3] < 2.2  # lane centres; 3.2 would be side by side


def test_separating_removes_it(street, fixed):
    assert overlaps_at_the_crossroads(fixed["out"], street) == []
    assert fixed["result"]["moved"]


def test_separating_changes_no_movement(street, fixed):
    changes = compare.compare(street["net"], fixed["out"])
    for title in ("roads removed", "roads added", "movements removed", "movements added",
                  "roads with another number of lanes", "movements whose light changed"):
        assert changes[title] == [], title


def test_same_input_same_output(street):
    """Rebuilding with no patch gives the net back: every difference comes from the patch."""
    out = street["dir"] / "again.net.xml"
    build.build(build.options_of(street["net"]), str(street["osm"]), str(out))
    assert not any(compare.compare(street["net"], out).values())


def test_benchmark_is_not_overwritten(street):
    run = subprocess.run([sys.executable, repair.__file__, "--bench", str(street["net"]), "--osm",
                          str(street["osm"]), "--out", str(street["net"])], capture_output=True, text=True)
    assert run.returncode != 0 and "must not be the benchmark" in run.stderr


def test_shift_fades_out_away_from_the_junction():
    line = repair.shifted([(0.0, 0.0), (200.0, 0.0)], 2.0, (0.0, 0.0))  # driving east: right is south
    offsets = {round(x): y for x, y in line}
    assert offsets[0] == pytest.approx(-2.0) and offsets[30] == pytest.approx(-2.0)
    assert offsets[45] == pytest.approx(-1.0) and offsets[200] == 0.0


def test_waiting_spot_on_a_crossing_path_is_reported():
    """A hand-drawn case: a left turner waits exactly on the lane of the oncoming car."""
    lanes = {"in_0": [(0, -50), (0, 0)], "out_0": [(-20, 10), (-60, 10)], "on_0": [(-3, 50), (-3, 20)],
             "go_0": [(-3, -5), (-3, -50)], ":j_0_0": [(0, 0), (-3, 8)], ":j_2_0": [(-3, 8), (-20, 10)],
             ":j_1_0": [(-3, 20), (-3, -5)]}

    class Junction(dict):
        def findall(self, tag):
            return [dict(index="0", response="10"), dict(index="1", response="00")]

    node = Junction(incLanes="in_0 on_0")
    cons = [{"from": "in", "fromLane": "0", "to": "out", "toLane": "0", "via": ":j_0_0"},
            {"from": "on", "fromLane": "0", "to": "go", "toLane": "0", "via": ":j_1_0"}]
    net = (lanes, cons, {(":j_0", "0"): ":j_2_0"}, {"j": node}, {})
    row = waiting.waiting_spots("j", net)[0]
    assert row["blocks"] and row["blocks"][0][1] < waiting.CLEAR
    assert row["clear_spot"] is None or row["clear_spot"] < row["spot"]
    assert math.isclose(row["spot"], math.dist((0, 0), (-3, 8)), abs_tol=0.1)


def test_joining_two_map_points_gives_one_junction(street):
    out = street["dir"] / "joined.net.xml"
    build.build(build.options_of(street["net"]), str(street["osm"]), str(out), joins=[street["nodes"]])
    net = sumolib.net.readNet(str(out))
    assert net.hasNode("cluster_2_5") and not net.hasNode("2") and not net.hasNode("5")
    assert not net.hasEdge("16")  # the short road between them is now inside the junction


def test_rebuild_does_not_overwrite_the_old_runs_files(street):
    """The old run may have written a list of joined junctions; a rebuild must leave that file alone."""
    d = street["dir"]
    keep = d / "their_joins.nod.xml"
    keep.write_text("theirs")
    options = build.options_of(street["net"])
    groups = {g.tag: g for g in options}
    groups["output"].append(build.ET.Element("junctions.join-output", value=str(keep)))
    build.build(options, street["osm"], d / "again.net.xml")
    assert keep.read_text() == "theirs"
    assert (d / "again.net.xml").exists()
