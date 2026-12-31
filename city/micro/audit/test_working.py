"""ASSUMED toy roads and logs. Run the actual gate decisions."""
import json
from types import SimpleNamespace

import pytest
import sumolib

import control
import gates
import loadtest
from findings import bug, check, require_refusal


def compare(path, monkeypatch, *, cars=("v",), routed=1, depart=0,
            seed=7, end=7200, teleport=300, jumps=("v",), test_events=1):
    # Replace only the external routing and simulation with known results.
    def vehicles(ids, time):
        return "<routes>" + "".join(
            f'<vehicle id="{v}" depart="{time}"><route edges="a b"/></vehicle>'
            for v in ids) + "</routes>"

    (path / "sample.rou.xml").write_text(vehicles(cars, 0))
    (path / "bench.xml").write_text(vehicles(cars, depart))
    if teleport == -1:
        test_events = 0
    report = {"share of all trips": 0.3, "trips drawn": len(cars), "teleports": test_events,
              "cars teleported": min(len(cars), test_events),
              "simulated seconds": end, "teleport after s": teleport}
    if seed is not None:
        report["seed"] = seed
    (path / "loadtest.json").write_text(json.dumps(report))
    log = path / "sumo.log"
    log.write_text("".join(f"Teleporting vehicle '{v}'; waited too long (jam), lane='a_0'\n"
                           for v in jumps))
    stats = path / "stats.xml"
    stats.write_text('<statistics><vehicles running="0"/></statistics>')

    def route(trips, net, out):
        assert [(v, float(t)) for v, t, _, _ in trips] == [(v, depart) for v in cars]
        return "routes", routed

    monkeypatch.setattr(control, "write_and_route", route)
    used = {}

    def run(net, routes, out, end=7200, teleport=300, seed=42):
        used.update(seed=seed, end=end, teleport=teleport)
        return log, stats

    monkeypatch.setattr(loadtest, "run", run)
    control.main(["--test", str(path), "--bench-net", "old", "--bench-trips",
                  str(path / "bench.xml"), "--out", str(path)])
    result = json.loads((path / "control.json").read_text())
    assert result["trips wanted"] == len(cars)
    assert result["trips routed"] == routed
    assert result["teleports"] == len(jumps)
    return result["gate"]["result"], used


def test_matched_seed_and_margin(tmp_path, monkeypatch):
    verdict, used = compare(tmp_path, monkeypatch)
    assert verdict == "PASS" and used["seed"] == 7
    assert control.judge(5, 4)["result"] == "PASS"
    assert control.judge(6, 4)["result"] == "FAIL"


@bug("control.py:86-96 compares raw totals despite absent or unequal demand")
@pytest.mark.parametrize("options", [
    dict(cars=(), routed=0, jumps=(), test_events=0),
    dict(cars=("v", "w"), routed=1),
    dict(depart=40),
], ids=["empty", "unrouted", "shifted"])
def test_same_trips(tmp_path, monkeypatch, options):
    verdict, _ = compare(tmp_path, monkeypatch, **options)
    require_refusal(verdict)


@bug("control.py:88-89 guesses a missing seed")
def test_unknown_seed(tmp_path, monkeypatch):
    verdict, used = compare(tmp_path, monkeypatch, seed=None)
    if verdict == "PASS":
        assert used["seed"] == 42
    require_refusal(verdict)


@bug("control.py:89 ignores the recorded duration and teleport setting")
@pytest.mark.parametrize("settings", [dict(end=600), dict(teleport=-1)])
def test_same_settings(tmp_path, monkeypatch, settings):
    verdict, used = compare(tmp_path, monkeypatch, **settings)
    if verdict == "PASS":
        key, = settings
        check(used[key], settings[key], {"end": 7200, "teleport": 300}[key])
    else:
        require_refusal(verdict)


@bug("control.py:94-96 compares events against a cars rule")
def test_repeat_lift(tmp_path, monkeypatch):
    # One car lifted twice versus one car lifted once.
    verdict, _ = compare(tmp_path, monkeypatch, test_events=2)
    check(verdict, "PASS", "FAIL")


@bug("loadtest.py:42-46 counts only vehicles with specific whitespace")
def test_sample_format(tmp_path):
    source = tmp_path / "in.xml"
    source.write_text('<routes><vehicle id="v" depart="0"><route edges="a"/></vehicle></routes>')
    check(loadtest.sample(source, tmp_path / "out.xml", share=1), 1, 0)


def test_internal_junction_and_log(tmp_path):
    net = SimpleNamespace(hasNode=lambda n: n == "J_1", getNode=str)
    assert loadtest.junction_of(net, ":J_1_2_0") == "J_1"
    log = tmp_path / "log"
    log.write_text("Teleporting vehicle 'v'; waited too long (wrong lane), lane='a_0'\n"
                   "Warning: collision\n")
    assert loadtest.read_log(log) == ([("v", "wrong lane", "a_0")], 1)


@bug("loadtest.py:127 labels events as cars within one place")
def test_place_cars():
    node = SimpleNamespace(getID=lambda: "J", getCoord=lambda: (0, 0),
                           getIncoming=list, getOutgoing=list)
    net = SimpleNamespace(hasNode=lambda n: True, getNode=lambda n: node,
                          convertXY2LonLat=lambda x, y: (x, y))
    rows, count = loadtest.worst_places(net, [("v", "wrong lane", ":J_0_0")] * 2, [])
    assert count == 1
    check(rows[0]["cars teleported"], 1, 2)


def roads(path, links, lengths):
    """A small directed graph. All links meet at J."""
    edges = "".join(
        f'<edge id="{e}" from="J" to="J" priority="1" type="highway.residential">'
        f'<lane id="{e}_0" index="0" speed="10" length="{length}" shape="0,0 1,0"/></edge>'
        for e, length in lengths.items())
    turns = "".join(f'<connection from="{a}" to="{b}" fromLane="0" toLane="0" dir="s" state="M"/>'
                    for a, b in links)
    path.write_text('<net version="1.20">' + edges + '<junction id="J" type="priority" x="0" y="0" incLanes="" '
                    'intLanes="" shape="0,0"/>' + turns + '</net>')
    return sumolib.net.readNet(str(path))


@bug("gates.py:146-156 visiting a shared piece first by a longer path hides a valid turn")
def test_bridge(tmp_path):
    # Long route to m costs 55 m. Short one costs 15, then 10 to x.
    net = roads(tmp_path / "net", ["as", "al", "lm", "sm", "mx", "xb"],
                dict(a=100, b=100, s=10, l=50, m=5, x=10))
    check(gates.reachable(net, "a", {"b"}, set(), 60), True, False)


@bug("gates.py:167-175 silently ignores turns with missing translation")
def test_unmapped_turn(tmp_path):
    old = roads(tmp_path / "old", ["ab"], dict(a=50, b=50))
    new = roads(tmp_path / "new", [], dict(a=50, b=50))
    check(gates.lost_turns(old, new, {}), [("a", "b", "s")], [])


@bug("gates.py:305-307 misses max speed before from")
def test_fast_start(tmp_path):
    net = roads(tmp_path / "net", [], dict(a=50))
    trips = tmp_path / "trips"
    trips.write_text('<routes><trip id="v" depart="0" departSpeed="max" from="a" to="a"/></routes>')
    check(gates.fast_starts(net, trips), 1, 0)


def decisions(tmp_path, trips=1, lights=True, audit=None):
    path = tmp_path / "net"
    net = roads(path, ["ab", "ba"], dict(a=4900, b=4899.9, c=200.1))
    ends = {"trips": trips, "zone pairs that differ": 0,
            "geography": {k: {"new point outside its zone": 0} for k in ("start", "end")},
            "starts before": {"different street pieces used": trips},
            "starts after": {"different street pieces used": trips}}
    report = {"net": path, "bench": path, "light check": {"lights the repair refused": 0},
              "routing": {"trips": trips, "routed": trips, "no route": 0}, "trip ends": ends}
    if audit is not None:
        report["light audit"] = audit
    if lights:
        report["lights"] = {"still new": 0}
    demand = tmp_path / "trips.xml"
    trip = '<trip id="v" depart="0" from="a" to="b"/>' if trips else ""
    demand.write_text("<routes>" + trip + "</routes>")
    rules = SimpleNamespace(banned=lambda *args: False)
    rows = gates.all_gates(net, net, report, rules, rules, {"a": ["a"], "b": ["b"], "c": ["c"]}, demand)
    return {row["gate"]: row["result"] for row in rows}


@bug("gates.py:87,318 rounds 9799.9 / 10000 up before testing 98 percent")
def test_share(tmp_path):
    check(decisions(tmp_path)["largest connected part"], "FAIL", "PASS")


@bug("gates.py:365 treats missing lights report as zero unsupported lights")
def test_missing_lights(tmp_path):
    require_refusal(decisions(tmp_path, lights=False)["no light added without evidence"])


@bug("gates.py:370-380 empty demand looks clean")
@pytest.mark.parametrize("name", ["every trip can be driven", "zone to zone totals unchanged",
                                  "no trip end moved to another zone", "no full-speed start on a small street"])
def test_empty_trips(tmp_path, name):
    rows = decisions(tmp_path, trips=0)
    assert rows["trip starts spread over streets"] == "FAIL"
    require_refusal(rows[name])


def test_known_mapping(tmp_path):
    bench = tmp_path / "bench.xml"
    bench.write_text('<routes><vehicle id="v" depart="1.5"><route edges="a b"/></vehicle></routes>')
    trips = control.frozen_trips(bench, control.wanted_cars(bench), {"b": ["b", "b~1"]})
    assert trips == [("v", "1.5", "a", "b~1")]
    net = roads(tmp_path / "net", ["ab", "ba", "bc"], dict(a=4900, b=4899.9, c=200.1))
    assert gates.connected(net)["share"] == 0.98
    assert gates.traps(net)["pieces"] == 1
    assert gates.dead_ends(net) == []  # all residential


@bug("control.py:30 ignores IDs when depart precedes id")
def test_wanted_cars(tmp_path):
    path = tmp_path / "sample.xml"
    path.write_text('<routes><vehicle depart="0" id="v"><route edges="a b"/></vehicle></routes>')
    check(control.wanted_cars(path), {"v"}, set())


@bug("loadtest.py:69-70 counts collision totals as warning lines")
def test_zero_warnings(tmp_path):
    path = tmp_path / "log"
    path.write_text("Collisions: 0\n")
    check(loadtest.read_log(path), ([], 0), ([], 1))


@bug("gates.py:367-369 an incomplete light audit passes with no missing count")
def test_partial_audit(tmp_path):
    gate = "every confirmed light is in the map"
    assert decisions(tmp_path)[gate] == "INFO"
    assert decisions(tmp_path, audit={"confirmed, missing, could not be added": 1})[gate] == "FAIL"
    check(decisions(tmp_path, audit={"checked": 1})[gate], "INFO", "PASS")
