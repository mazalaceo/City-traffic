"""ASSUMED toy roads and logs. Run the actual gate decisions."""
import json
from types import SimpleNamespace

import pytest
import sumolib

import control
import gates
import loadtest
from findings import check, require_refusal


def compare(path, monkeypatch, *, cars=("v",), routed=1, depart=0,
            seed=7, end=7200, teleport=300, jumps=("v",), test_events=1, wrong_id=False, loaded=None, record=False):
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

    def outputs(folder, events, n):
        folder.mkdir(exist_ok=True)
        log = folder / "sumo.log"
        log.write_text("".join(f"Teleporting vehicle '{v}'; waited too long (jam), lane='a_0'\n"
                               for v in events))
        stats = folder / "stats.xml"
        collision = '<collision.action value="warn"/><collision.check-junctions value="true"/>' if record else ""
        stats.write_text(f'<!--<seed value="{seed}"/><end value="{end}"/>'
                         f'<time-to-teleport value="{teleport}"/>{collision}-->'
                         f'<statistics><performance end="{end}"/><teleports total="{len(events)}"/>'
                         f'<vehicles loaded="{n}" inserted="{n}" waiting="0" running="0"/></statistics>')
        return str(log), str(stats)

    outputs(path, (list(cars) * test_events)[:test_events], len(cars) if loaded is None else loaded)

    def route(trips, net, out):
        assert [(v, float(t)) for v, t, _, _ in trips] == [(v, depart) for v in cars]
        routes = path / "routed.xml"
        routes.write_text(vehicles(["other"] if wrong_id else cars[:routed], depart))
        return str(routes), routed

    monkeypatch.setattr(control, "write_and_route", route)
    used = {}

    def run(net, routes, out, end=7200, teleport=300, seed=42, record=False):
        used.update(seed=seed, end=end, teleport=teleport, record=record)
        return outputs(path / "control", jumps, routed)

    monkeypatch.setattr(loadtest, "run", run)
    control.main(["--test", str(path), "--bench-net", "old", "--bench-trips",
                  str(path / "bench.xml"), "--out", str(path / "control")])
    result = json.loads((path / "control/control.json").read_text())
    if result["gate"]["result"] == "INCONCLUSIVE":
        assert result["gate"]["reason"]
        return "INCONCLUSIVE", used
    assert result["gate"]["new map events"] == test_events
    assert result["gate"]["frozen map events"] == len(jumps)
    assert result["cars teleported"] == len(set(jumps))
    assert result["trips wanted"] == len(cars)
    assert result["trips routed"] == routed
    assert result["teleports"] == len(jumps)
    return result["gate"]["result"], used


def test_matched_seed_and_margin(tmp_path, monkeypatch):
    verdict, used = compare(tmp_path, monkeypatch)
    assert verdict == "PASS" and used["seed"] == 7
    assert control.judge(5, 4)["result"] == "PASS"
    assert control.judge(6, 4)["result"] == "FAIL"


@pytest.mark.parametrize("options", [
    dict(cars=(), routed=0, jumps=(), test_events=0),
    dict(cars=("v", "w"), routed=1),
    dict(depart=40),
], ids=["empty", "unrouted", "shifted"])
def test_same_trips(tmp_path, monkeypatch, options):
    verdict, _ = compare(tmp_path, monkeypatch, **options)
    require_refusal(verdict)


def test_unknown_seed(tmp_path, monkeypatch):
    verdict, used = compare(tmp_path, monkeypatch, seed=None)
    assert verdict == "INCONCLUSIVE" and not used


@pytest.mark.parametrize("settings", [dict(end=600), dict(teleport=-1)])
def test_same_settings(tmp_path, monkeypatch, settings):
    jumps = () if settings.get("teleport") == -1 else ("v",)
    verdict, used = compare(tmp_path, monkeypatch, jumps=jumps, **settings)
    key, = settings
    assert verdict == "PASS" and used[key] == settings[key]


def test_repeat_in_control(tmp_path, monkeypatch):
    # The two new lifts are different cars. Both control lifts are the same car.
    verdict, _ = compare(tmp_path, monkeypatch, cars=("v", "w"), routed=2,
                         jumps=("v", "v"), test_events=2)
    assert verdict == "FAIL"


def test_repeat_lift(tmp_path, monkeypatch):
    # One car lifted twice versus one car lifted once.
    verdict, _ = compare(tmp_path, monkeypatch, test_events=2)
    check(verdict, "PASS", "FAIL")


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


def test_place_cars():
    node = SimpleNamespace(getID=lambda: "J", getCoord=lambda: (0, 0),
                           getIncoming=list, getOutgoing=list)
    net = SimpleNamespace(hasNode=lambda n: True, getNode=lambda n: node,
                          convertXY2LonLat=lambda x, y: (x, y))
    rows, count = loadtest.worst_places(net, [("v", "wrong lane", ":J_0_0")] * 2, [])
    assert count == 1
    check(rows[0]["cars teleported"], 1, 2)
    assert rows[0]["teleports"] == 2 and rows[0]["reasons"] == "wrong lane 2"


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


def test_bridge(tmp_path):
    # Long route to m costs 55 m. Short one costs 15, then 10 to x.
    net = roads(tmp_path / "net", ["as", "al", "lm", "sm", "mx", "xb"],
                dict(a=100, b=100, s=10, l=50, m=5, x=10))
    check(gates.reachable(net, "a", {"b"}, set(), 60), True, False)


def test_unmapped_turn(tmp_path):
    old = roads(tmp_path / "old", ["ab"], dict(a=50, b=50))
    new = roads(tmp_path / "new", [], dict(a=50, b=50))
    check(gates.lost_turns(old, new, {}), [("a", "b", "s")], [])


def test_fast_start(tmp_path):
    net = roads(tmp_path / "net", [], dict(a=50))
    trips = tmp_path / "trips"
    trips.write_text('<routes><trip id="v" depart="0" departSpeed="max" from="a" to="a"/></routes>')
    check(gates.fast_starts(net, trips), 1, 0)


def decisions(tmp_path, trips=1, lights=True, audit=None, speed='departSpeed="0"', count=None,
              zones='fromTaz="z0" toTaz="z1"', starts=None, found=None, inside=4899.9):
    path = tmp_path / "net"
    net = roads(path, ["ab", "ba"], dict(a=4900, b=inside, c=5100-inside))
    ends = {"trips": trips, "zone pairs that differ": 0,
            "geography": {k: {"new point outside its zone": 0} for k in ("start", "end")},
            "starts before": {"different street pieces used": trips},
            "starts after": {"different street pieces used": trips}}
    report = {"net": path, "bench": path, "light check": {"lights the repair refused": 0},
              "routing": {"trips": trips, "routed": trips, "no route": 0}, "trip ends": ends}
    if starts is not None:
        ends["starts after"]["different street pieces used"] = starts
    if count is not None:
        report["routing"]["routed"] = count
    if audit is not None:
        report["light audit"] = audit
    if lights:
        report["lights"] = {"still new": 0}
    demand = tmp_path / "trips.xml"
    trip = f'<trip id="v" depart="0" from="a" to="b" {zones} {speed}/>' if trips else ""
    demand.write_text("<routes>" + trip + "</routes>")
    rules = SimpleNamespace(banned=lambda *args: False)
    if found is None:
        found = {"a": ["a"], "b": ["b"], "c": ["c"]}
    rows = gates.all_gates(net, net, report, rules, rules, found, demand)
    return {row["gate"]: row["result"] for row in rows}


def test_share(tmp_path):
    check(decisions(tmp_path)["largest connected part"], "FAIL", "PASS")
    assert decisions(tmp_path, inside=4900)["largest connected part"] == "PASS"


def test_missing_lights(tmp_path):
    require_refusal(decisions(tmp_path, lights=False)["no light added without evidence"])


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


def test_wanted_cars(tmp_path):
    path = tmp_path / "sample.xml"
    path.write_text('<routes><vehicle depart="0" id="v"><route edges="a b"/></vehicle></routes>')
    check(control.wanted_cars(path), {"v"}, set())


def test_zero_warnings(tmp_path):
    path = tmp_path / "log"
    path.write_text("Collisions: 0\n")
    check(loadtest.read_log(path), ([], 0), ([], 1))


def test_partial_audit(tmp_path):
    gate = "every confirmed light is in the map"
    assert decisions(tmp_path)[gate] == "INFO"
    assert decisions(tmp_path, audit={"confirmed, missing, could not be added": 1})[gate] == "FAIL"
    check(decisions(tmp_path, audit={"checked": 1})[gate], "INFO", "PASS")


def test_recorded_control(tmp_path, monkeypatch):
    verdict, used = compare(tmp_path, monkeypatch, record=True, end=600)
    assert verdict == "PASS" and used["record"] and used["end"] == 600


@pytest.mark.parametrize("bad", [dict(wrong_id=True), dict(loaded=0), dict(cars=("v", "v")),
                                 dict(jumps=("other",))])
def test_evidence(tmp_path, monkeypatch, bad):
    verdict, _ = compare(tmp_path, monkeypatch, **bad)
    assert verdict == "INCONCLUSIVE"


def test_named_route_and_type(tmp_path):
    source = tmp_path / "r.xml"
    source.write_text('<routes><vType id="t"/><route edges="a b" id="route"/>'
                      '<vehicle depart="0" type="t" route="route" id="v"/></routes>')
    out = tmp_path / "sample.xml"
    assert loadtest.sample(source, out, 1) == 1
    assert 'vType id="t"' in out.read_text()
    assert control.frozen_trips(out, {"v"}) == [("v", "0", "a", "b")]


def test_trip_evidence(tmp_path):
    gate = "no full-speed start on a small street"
    rows = decisions(tmp_path, audit={"confirmed, missing, could not be added": 0})
    for name in (gate, "every trip can be driven", "zone to zone totals unchanged",
                 "no trip end moved to another zone", "no light added without evidence",
                 "every confirmed light is in the map"):
        assert rows[name] == "PASS"
    assert decisions(tmp_path, speed="")[gate] == "INCONCLUSIVE"
    assert decisions(tmp_path, count=0)["every trip can be driven"] != "PASS"


def test_unknown_road(tmp_path):
    net = roads(tmp_path / "net", [], dict(a=50))
    path = tmp_path / "t"
    path.write_text('<routes><trip id="v" from="z" to="a" departSpeed="max"/></routes>')
    with pytest.raises(ValueError, match="z"):
        gates.fast_starts(net, path)


def test_bridge_boundary(tmp_path):
    net = roads(tmp_path / "net", ["as", "sb"], dict(a=5, s=60, b=5))
    assert gates.reachable(net, "a", {"b"}, set(), 60)
    assert not gates.reachable(net, "a", {"b"}, set(), 59)


def test_unlocated_lift(tmp_path):
    path = tmp_path / "log"
    path.write_text("Warning: Teleporting vehicle 'v'; waited too long (jam), time=300.00.\n"
                    "Collisions: 0\nWarning: vehicle collision\n")
    assert loadtest.read_log(path) == ([("v", "jam", "")], 1)


def test_missing_zone(tmp_path):
    rows = decisions(tmp_path, zones='fromTaz="z0"')
    assert rows["zone to zone totals unchanged"] == "INCONCLUSIVE"
    assert rows["no trip end moved to another zone"] == "INCONCLUSIVE"
    assert rows["no full-speed start on a small street"] == "PASS"


@pytest.mark.parametrize("setting", ['<begin value="100"/>', '<step-length value="0.5"/>'])
def test_wrong_clock(tmp_path, setting):
    stats = tmp_path / "stats.xml"
    stats.write_text('<!--<seed value="7"/><end value="600"/><time-to-teleport value="300"/>'
                     f'{setting}--><statistics><performance end="600"/><teleports total="0"/>'
                     '<vehicles loaded="1" inserted="1" waiting="0" running="0"/></statistics>')
    with pytest.raises(ValueError, match="clock"):
        loadtest.evidence(stats, [], {"v": 150}, 7, 600, 300)


def test_build_evidence(tmp_path):
    gate = "no benchmark turn lost"
    assert decisions(tmp_path)[gate] == "PASS"
    assert decisions(tmp_path, found={})[gate] == "INCONCLUSIVE"
    assert decisions(tmp_path, count=True)["every trip can be driven"] == "INCONCLUSIVE"


def test_impossible_start_count(tmp_path):
    assert decisions(tmp_path, starts=2)["trip starts spread over streets"] == "INCONCLUSIVE"


def test_mixed_demand(tmp_path):
    net = roads(tmp_path / "net", [], dict(a=50))
    path = tmp_path / "t"
    path.write_text('<routes><trip id="v" from="a" to="a" departSpeed="0"/>'
                    '<vehicle id="w" depart="0"><route edges="a"/></vehicle></routes>')
    with pytest.raises(ValueError, match="vehicle"):
        gates.fast_starts(net, path)


def test_valid_start_spread(tmp_path):
    net = roads(tmp_path / "net", ["ab", "ba"], dict(a=50, b=50))
    path = tmp_path / "t"
    path.write_text('<routes><trip id="v" from="a" to="b" departSpeed="0" depart="0"/>'
                    '<trip id="w" from="b" to="a" departSpeed="0" depart="1"/></routes>')
    report = {"routing": {"trips": 2, "routed": 2, "no route": 0},
              "trip ends": {"trips": 2, "starts before": {"different street pieces used": 1},
                            "starts after": {"different street pieces used": 2}}}
    rows = {r["gate"]: r["result"] for r in gates.trip_gates(net, report, path)}
    assert rows["trip starts spread over streets"] == "PASS"
