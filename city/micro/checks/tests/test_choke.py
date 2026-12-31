"""choke.py on tiny SUMO runs where the right answer is known.  A four-way junction with a light, one hour."""
import random

import pytest

import choke
import netfile
import runfiles
from conftest import build, cross_roads, flow, set_program, write_routes
from stuck import check_stuck

END = 3600


def drive(folder, net, routes, act=lambda traci, t: None, exit_times=True, seed=1, record_from=0, end=END, positions=False):
    import traci
    out = str(folder)
    options = runfiles.sumo_options(out, net, [routes], seed, end)
    if exit_times and not positions:          # the big position file is not needed then: leave it out
        for name in ("--fcd-output", "--fcd-output.attributes"):
            del options[options.index(name):options.index(name) + 2]
    if record_from:
        options += ["--device.fcd.begin", str(record_from)]
    if exit_times:
        options += ["--vehroute-output.exit-times", "true"]
    traci.start([runfiles.sumo_binary()] + options)
    try:
        for t in range(end):
            traci.simulationStep()
            act(traci, t)
    finally:
        traci.close()
    return out


def check(run, net, routes):
    r = choke.check_choke(run, net, routes)
    print(r["status"], *r["lines"], sep="\n")
    return r


def places(r, status):
    return [f for f in r["data"]["places"] if f["status"] == status]


# cars from the west going east, much more than the light can pass, and some cross traffic
BUSY = flow("we", ["w_in", "e_out"], 1400, END) + flow("sn", ["s_in", "n_out"], 300, END)


@pytest.fixture(scope="module")
def one_lane(tmp_path_factory):
    folder = tmp_path_factory.mktemp("choke")
    return folder, cross_roads(folder)


def test_steady_overload_passes(one_lane):
    folder, net = one_lane
    routes = write_routes(folder / "busy.xml", BUSY)
    r = check(drive(folder / "steady", net, routes), net, routes)
    assert r["status"] == "PASS" and r["data"]["judged"] >= 2          # the road entry and the light approach
    assert not r["data"]["places"]


def test_uneven_arrivals_and_falling_demand_pass(one_lane):
    folder, net = one_lane
    dice = random.Random(5)
    cars = [("a%d" % i, round(dice.uniform(0, 1800)), ["w_in", "e_out"]) for i in range(750)]   # busy half hour
    cars += [("b%d" % i, round(dice.uniform(1800, END)), ["w_in", "e_out"]) for i in range(100)]  # then quiet
    routes = write_routes(folder / "falling.xml", cars)
    r = check(drive(folder / "falling", net, routes), net, routes)
    assert r["status"] == "PASS" and r["data"]["judged"] >= 1
    assert not r["data"]["places"] and not r["data"]["before_queue"]


def test_one_direction_stops_coming(tmp_path, monkeypatch):
    """Two lanes; straight-ahead demand ends after half an hour, the right turns go on: far fewer cars pass."""
    net = cross_roads(tmp_path, lanes=2)
    cars = flow("s", ["w_in", "e_out"], 1100, 1800) + flow("r", ["w_in", "s_out"], 900, END)
    routes = write_routes(tmp_path / "r.xml", cars)
    run = drive(tmp_path / "run", net, routes)
    assert check(run, net, routes)["status"] == "PASS"
    monkeypatch.setattr(choke, "SHARE", 9)             # without the "every big direction waits" rule ...
    r = check(run, net, routes)
    assert r["data"]["places"], "... the same run would be called a loss: the rule is doing its job"


def slow_exit(traci, t):
    if t == 1500:
        traci.lane.setMaxSpeed("e_out_0", 0.8)          # the way out crawls from now on; nothing ever stops


def test_crawling_exit_fails_although_nothing_is_stuck(one_lane):
    folder, net = one_lane
    routes = write_routes(folder / "busy2.xml", BUSY)
    run = drive(folder / "crawl", net, routes, slow_exit, positions=True)         # stuck.py needs them
    r = check(run, net, routes)
    assert r["status"] == "FAIL"
    first = places(r, "FAIL")[0]
    assert first["road"] == "w_in" and 1400 <= first["begin"] <= 2200 and first["loss"] >= 0.5
    assert first["outcome"] == "no way out" and first["held"][-1] == "e_out"     # held up to where trips end
    assert check_stuck(run, net, routes)["status"] == "PASS"              # the old check cannot see it


# the car that stops comes from the quiet side road, so it gets into the map on time
def test_exit_that_fills_up_and_blocks_fails(one_lane):
    folder, net = one_lane
    stop = '<stop lane="e_out_0" endPos="190" duration="%d"/>'
    routes = write_routes(folder / "block.xml", BUSY + [("block", 1500, ["s_in", "e_out"], "", stop % 3000)])
    r = check(drive(folder / "block", net, routes), net, routes)
    first = places(r, "FAIL")[0]
    assert r["status"] == "FAIL" and first["loss"] > 0.8 and first["outcome"] == "no way out"


def test_a_blockage_that_recovers_is_only_an_alert(one_lane):
    folder, net = one_lane
    stop = '<stop lane="e_out_0" endPos="190" duration="%d"/>'
    routes = write_routes(folder / "once.xml", BUSY + [("block", 1500, ["s_in", "e_out"], "", stop % 500)])
    r = check(drive(folder / "once", net, routes), net, routes)
    assert r["status"] == "PASS" and places(r, "ALERT") and not places(r, "FAIL")
    assert any(f["recovered"] for f in places(r, "ALERT"))


def test_without_exit_times_the_position_file_gives_the_same(one_lane):
    folder, net = one_lane
    routes = write_routes(folder / "busy3.xml", BUSY)
    a = check(drive(folder / "timed", net, routes, slow_exit), net, routes)
    b = check(drive(folder / "untimed", net, routes, slow_exit, exit_times=False), net, routes)
    assert "position file" in b["lines"][1]
    key = lambda r: {(f["kind"], f["road"], f["status"], f["outcome"], f["begin"]) for f in r["data"]["places"]}
    assert a["status"] == b["status"] == "FAIL" and key(a) == key(b)


def test_a_position_file_that_starts_late(one_lane):
    """Cars that finished before the recording began must not count as still on their road."""
    folder, net = one_lane
    routes = write_routes(folder / "late.xml", BUSY)
    r = check(drive(folder / "late", net, routes, exit_times=False, record_from=900), net, routes)
    assert r["status"] == "PASS" and r["data"]["judged"] >= 2 and not r["data"]["places"]
    cars, _ = choke.read_cars(folder / "late", [routes])
    choke.times_from_positions(folder / "late", cars)
    finished = [c for c in cars.values() if "arrive" in c]
    assert finished and all(len(c["left"]) == len(c["roads"]) for c in finished)


def test_a_good_level_before_any_queue_is_not_seen(one_lane):
    """Room to spare at first (no queue), then the way out crawls.  The rule has no good level: a blind spot."""
    folder, net = one_lane
    routes = write_routes(folder / "light.xml", flow("we", ["w_in", "e_out"], 700, END))
    r = check(drive(folder / "light", net, routes, slow_exit), net, routes)
    assert r["status"] == "PASS" and not r["data"]["places"]
    assert any("decides nothing" in line for line in r["lines"])             # it is only mentioned


def test_a_quiet_run_passes(one_lane):
    folder, net = one_lane
    routes = write_routes(folder / "quiet.xml", flow("q", ["w_in", "e_out"], 200, END))
    r = check(drive(folder / "quiet", net, routes), net, routes)
    assert r["status"] == "PASS" and "no lasting queues" in r["lines"]


def test_queues_that_cannot_be_judged_are_inconclusive(one_lane):
    """A run of 700 s: there is a queue, but too few windows to compare."""
    folder, net = one_lane
    routes = write_routes(folder / "short.xml", BUSY)
    r = check(drive(folder / "short", net, routes, end=800), net, routes)
    assert r["status"] == "INCONCLUSIVE" and r["data"]["waited"] and not r["data"]["judged"]


# ---------- a long road that fills up: fewer cars get IN, but the light works as before ----------
def long_road(folder):
    ends = {"w": (-3000, 0), "e": (200, 0), "s": (0, -200), "n": (0, 200)}
    edges = [(f"{k}_in", k, "C", 1) for k in ends] + [(f"{k}_out", "C", k, 1) for k in ends]
    return build(folder, {"C": (0, 0, 'type="traffic_light"'), **ends}, edges)


def test_a_road_that_fills_up_passes(tmp_path):
    """1,300 cars an hour on a 3 km road: cars ENTERING get fewer only because the road fills up."""
    net = long_road(tmp_path)
    routes = write_routes(tmp_path / "r.xml", flow("we", ["w_in", "e_out"], 1300, END)
                          + flow("sn", ["s_in", "n_out"], 300, END) + flow("ns", ["n_in", "w_out"], 300, END))
    r = check(drive(tmp_path / "run", net, routes), net, routes)
    assert r["status"] == "PASS"
    assert not [f for f in r["data"]["places"] if f["status"] != "ALERT"]


def test_a_road_that_fills_up_passes_under_heavy_demand(tmp_path):
    """The hard case: far more cars than 2.5 times what the light passes, and a short green."""
    net = long_road(tmp_path)
    links = netfile.Net(net).links
    ours = {k["li"] for k in links if k["frm"] in ("w_in", "e_in") and k["tl"]}
    size = max(k["li"] for k in links if k["tl"]) + 1
    state = lambda mine, other: "".join(mine if i in ours else other for i in range(size))
    net = set_program(net, tmp_path / "short.net.xml", "C", [(25, state("g", "r")), (3, state("y", "r")),
                                                             (59, state("r", "g")), (3, state("r", "y"))])
    fast = 'departSpeed="max"'
    cars = [(*c, fast) for c in flow("we", ["w_in", "e_out"], 2400, END)]
    cars += flow("sn", ["s_in", "n_out"], 300, END) + flow("ns", ["n_in", "w_out"], 300, END)
    routes = write_routes(tmp_path / "r.xml", cars)
    run = drive(tmp_path / "run", net, routes)
    r = check(run, net, routes)
    assert r["status"] == "PASS"
    entry = [f for f in r["data"]["places"] if f["kind"] == "entry" and f["road"] == "w_in"]
    # half as many get in, past the FAIL limits, and it is still not called a fault: the light works as before
    assert entry and entry[0]["level"] == "FAIL" and entry[0]["outcome"] == "spillback"
    timed, _ = choke.read_cars(run, [routes])
    passed = sum(1 for c in timed.values() if c["roads"][0] == "w_in" and c["left"])
    assert 2400 >= 2.5 * passed


# ---------- two lights, 2 km apart: w_in -> [C] -> mid -> [D] -> e_out ----------
def two_lights(folder, green_at_d):
    nodes = {"W": (-200, 0), "C": (0, 0, 'type="traffic_light"'), "D": (2000, 0, 'type="traffic_light"'),
             "E": (2200, 0), "Cn": (0, 200), "Cs": (0, -200), "Dn": (2000, 200), "Ds": (2000, -200)}
    edges = [("w_in", "W", "C", 1), ("mid", "C", "D", 1), ("e_out", "D", "E", 1), ("c_in", "Cn", "C", 1),
             ("c_out", "C", "Cs", 1), ("d_in", "Dn", "D", 1), ("d_out", "D", "Ds", 1)]
    net = build(folder, nodes, edges)
    for light, road, green in (("C", "w_in", 45), ("D", "mid", green_at_d)):
        links = netfile.Net(net).links
        ours = {k["li"] for k in links if k["tl"] == light and k["frm"] == road}
        size = max(k["li"] for k in links if k["tl"] == light) + 1
        state = lambda mine, other: "".join(mine if i in ours else other for i in range(size))
        net = set_program(net, folder / f"{light}.net.xml", light,
                          [(green, state("G", "r")), (3, state("y", "r")),
                           (90 - green - 6, state("r", "G")), (3, state("r", "y"))])
    return net


THROUGH = [(*c, 'departSpeed="max"') for c in flow("we", ["w_in", "mid", "e_out"], 1400, END)]


def test_a_steady_bottleneck_that_spills_back_is_only_an_alert(tmp_path):
    """D passes a steady 1 car per 2.5 s of its green.  Once mid is full, C can pass no more than D."""
    net = two_lights(tmp_path, green_at_d=18)
    routes = write_routes(tmp_path / "r.xml", THROUGH)
    r = check(drive(tmp_path / "run", net, routes), net, routes)
    assert r["status"] == "PASS"
    upstream = [f for f in r["data"]["places"] if f["road"] == "w_in" and f["kind"] == "approach"][0]
    assert upstream["level"] == "FAIL" and upstream["outcome"] == "spillback" and upstream["status"] == "ALERT"
    assert upstream["neck"][1][0] == "mid" and upstream["held"][-1] == "mid" and upstream["free"] == "e_out"
    assert any("SPILLBACK" in line and "mid -> e_out" in line for line in r["lines"])


def test_a_bottleneck_that_itself_slows_fails(tmp_path):
    """The same road, but D's green shrinks from 27 s to 9 s at second 1500."""
    net = two_lights(tmp_path, green_at_d=27)
    routes = write_routes(tmp_path / "r.xml", THROUGH)

    def shorten(traci, t):
        if t == 1500:
            logic = traci.trafficlight.getAllProgramLogics("D")[0]
            for phase, seconds in zip(logic.phases, (9, 3, 75, 3)):
                phase.duration = phase.minDur = phase.maxDur = seconds
            traci.trafficlight.setProgramLogic("D", logic)

    r = check(drive(tmp_path / "run", net, routes, shorten), net, routes)
    assert r["status"] == "FAIL"
    neck = next(n for n in r["data"]["necks"].values() if n["road"] == "mid")
    assert neck["worst"]["status"] == "FAIL" and neck["worst"]["loss"] >= 0.5
    assert {f["outcome"] for f in places(r, "FAIL")} == {"bottleneck lost flow"}
    assert any("BOTTLENECK LOST FLOW: mid -> e_out" in line for line in r["lines"])


def test_a_short_road_is_held_by_the_cars_it_can_hold(tmp_path):
    net = build(tmp_path, {"A": (-100, 0), "B": (0, 0), "C": (12, 0), "D": (200, 0)},
                [("long", "A", "B", 2), ("short", "B", "C", 2), ("out", "C", "D", 2)])
    roads = choke.Roads(netfile.Net(net))
    assert roads.queue_needed("long", "short") == 4             # 2 lanes, 2 cars each
    assert roads.queue_needed("short", "out") == 2              # a piece this short holds 1 car per lane


def test_a_give_way_that_loses_to_busier_traffic_fails_and_shows_the_total(tmp_path):
    """A side road gives way to a main road that gets much busier after half an hour."""
    net = build(tmp_path, {"A": (-300, 0), "J": (0, 0, 'type="priority"'), "B": (300, 0), "S": (0, -300)},
                [("main_in", "A", "J", 1, 'priority="10"'), ("main_out", "J", "B", 1, 'priority="10"'),
                 ("side", "S", "J", 1, 'priority="1"')])
    main = flow("m", ["main_in", "main_out"], 300, 1800) + [("b%d" % i, 1800 + 3 * i, ["main_in", "main_out"])
                                                             for i in range(600)]
    cars = [(*c, 'departSpeed="max"') for c in main + flow("s", ["side", "main_out"], 1500, END)]
    routes = write_routes(tmp_path / "r.xml", cars)
    r = check(drive(tmp_path / "run", net, routes), net, routes)
    assert r["status"] == "FAIL"
    neck = next(n for n in r["data"]["necks"].values() if n["road"] == "side")
    total = [a + b for a, b in zip(neck["flow"], neck["other"])]
    assert sum(total[8:11]) > sum(total[2:5]) and sum(neck["flow"][8:11]) < 0.5 * sum(neck["flow"][2:5])
    assert any("Through the merge" in line for line in r["lines"])


def test_a_hold_up_in_a_circle_has_no_way_out():
    class Roads:
        def queue_needed(self, road, nxt):
            return 2
    held = {road: [(0, 100, nxt)] * 2 for road, nxt in (("a", "b"), ("b", "c"), ("c", "a"))}
    path, free, why = choke.follow("a", held, Roads(), 0, 100, 100)
    assert path == ["a", "b", "c"] and free is None and "circle" in why
    held["c"] = [(0, 100, "a")]                      # one waiting car is not a queue: c is free
    assert choke.follow("a", held, Roads(), 0, 100, 100) == (["a", "b"], "c", "free")
