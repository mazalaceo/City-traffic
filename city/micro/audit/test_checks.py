"""ASSUMED tiny run folders and hand-counted traces."""
import math

import pytest

import accounting
import choke
import gridlock
import netfile
import overlaps
import run_checks
import runfiles
import service
import shortlanes
import signals
import stuck
from findings import bug, check, require_refusal


def network(folder):
    edges = []
    for name, length in (("a", 100), ("b", 2), ("c", 2), ("d", 100)):
        edges.append(f'<edge id="{name}" to="{name}"><lane index="0" id="{name}_0" '
                     f'length="{length}" shape="0,0 {length},0"/></edge>')
    for a, b in ("ab", "bc", "cd"):
        edges.append(f'<edge id=":{a}_0" function="internal"><lane id=":{a}_0_0" '
                     'index="0" length="2" shape="0,0 2,0"/></edge>')
        edges.append(f'<connection from="{a}" to="{b}" fromLane="0" toLane="0" '
                     f'dir="s" via=":{a}_0_0"/>')
    path = folder / "net.xml"
    path.write_text("<net>" + "".join(edges) + "</net>")
    return netfile.Net(path)


def car(lane, pos=99, speed=0):
    return dict(lane=lane, pos=pos, speed=speed, x=pos, y=0, angle=90)


def watch(net, frames):
    turns = service.turns_of(net, set("abc"))
    return service.measure(net, frames, {}, {"v": list("abcd")}, turns)[0]


def test_internal_lane(tmp_path):
    net = network(tmp_path)
    seen = watch(net, [(0, {"v": car("a_0")}), (1, {"v": car(":b_0_0", 1, 6)})])
    assert seen["a", "b"]["through"] == 1
    assert service.upper(0) == pytest.approx(-math.log(.05))
    assert netfile.junction_of_lane(":J_2_4_0") == "J_2"


@bug("service.py:165-181 only credits the first of three known crossings")
def test_three_turns(tmp_path):
    seen = watch(network(tmp_path), [(0, {"v": car("a_0", speed=12)}),
                                     (1, {"v": car("d_0", 1, 12)})])
    check([seen[a, b]["through"] for a, b in ("ab", "bc", "cd")], [1, 1, 1], [1, 0, 0])


@bug("service.py:245-251 joins two stops across motion at the line")
def test_separate_stops(tmp_path):
    frames = [(t, {"v": car("a_0", pos, speed)}) for t, (pos, speed) in
              enumerate([(95, 0), (96, 1), (98, 2), (98, 0)])]
    wait = watch(network(tmp_path), frames)["a", "b"]["max_wait"]
    if wait > 1:
        check(wait, "at most 1 second", 3)


@bug("service.py:53,112 includes a final half-window as a full five-minute window")
def test_half_window(tmp_path):
    frames = [(t, {"v": car("a_0")}) for t in range(150)]
    row = watch(network(tmp_path), frames)["a", "b"]
    check(service.judge([row], 10, False)[2], [0], [1.875])


def run_folder(folder, seed, duration=300, crossings=4):
    folder.mkdir()
    files = {"seed": seed, "vehroute-output.write-unfinished": "true",
             "tripinfo-output.write-unfinished": "true"}
    head = "<!--" + "".join(f'<{k} value="{v}"/>' for k, v in files.items()) + "-->"
    routes = "<routes>" + "".join(
        f'<vehicle id="{i}" depart="{i}"><route edges="a b"/></vehicle>' for i in range(10)) + "</routes>"
    (folder / "routes.xml").write_text(routes)
    (folder / "vehroutes.xml").write_text(head + routes)
    (folder / "summary.xml").write_text(head + f'<summary><step time="0"/><step time="{duration-1}"/></summary>')
    with (folder / "fcd.xml").open("w") as f:
        f.write("<fcd-export>\n")
        for t in range(duration):
            f.write(f'<timestep time="{t}">\n')
            for v in range(min(t+1, 10)):
                # Ten waiting, then one leaves every ten seconds.
                passed = v < crossings and t >= 200 + v * 10
                if passed and t > 200 + v * 10:
                    continue
                lane, pos = (":a_0_0", 1) if passed else ("a_0", 99 - 8*v)
                f.write(f'<vehicle id="{v}" x="{pos}" y="0" speed="0" angle="90" lane="{lane}" pos="{pos}"/>\n')
            f.write("</timestep>\n")
        f.write("</fcd-export>\n")
    return folder


def compare(tmp_path, seeds, base=(), crossings=4):
    dirs = [run_folder(tmp_path / str(i), seed, crossings=crossings) for i, seed in enumerate(seeds + base)]
    assert [int(runfiles.options_used(d / "summary.xml")["seed"]) for d in dirs] == list(seeds + base)
    return service.check_service(network(tmp_path), dirs[:len(seeds)],
                                 [str(dirs[0] / "routes.xml")], dirs[len(seeds):], junctions={"a"})


def test_three_seeds(tmp_path):
    result = compare(tmp_path, (42, 43, 44), (44, 43, 42))
    row = result["data"]["turns"][0]
    assert result["status"] == "PASS" and row["cars"] == [4, 4, 4]
    assert row["floor"] == [3.8] * 3
    assert result["data"]["alerts"] == []


@bug("service.py:67,301-306 counts folders without checking distinct and matched seeds")
@pytest.mark.parametrize("new,old", [((7, 7, 7), ()), ((1, 2, 3), (4, 5, 6)), ((1, 2, 3), (1,))])
def test_seed_checks(tmp_path, new, old):
    require_refusal(compare(tmp_path, new, old)["status"])


@bug("gridlock.py:260 accepts 30 snapshots spanning only 290 seconds")
def test_short_recording(tmp_path):
    folder = run_folder(tmp_path / "run", 7, 301)
    (folder / "fcd.xml").write_text("<fcd-export>\n" + "".join(
        f'<timestep time="{t}"/>\n' for t in range(10, 301, 10)) + "</fcd-export>\n")
    result = gridlock.check_gridlock(folder, network(tmp_path), [folder / "routes.xml"])
    check(result["status"], "INCONCLUSIVE", "PASS")


@bug("gridlock.py:204-215 carries age from previous rings into a newly formed one")
def test_changed_ring(tmp_path, monkeypatch):
    # Two separate pairs until t=290, then partners change.
    def partner(self, v, cars, *args):
        return ("1032" if cars[v]["pos"] == 0 else "2301")[int(v)]

    monkeypatch.setattr(gridlock.Paths, "blocker", partner)
    frames = [(t, {str(i): car("a_0", int(t == 300)) for i in range(4)}) for t in range(0, 301, 10)]
    rings, longest = gridlock.find_rings(network(tmp_path), frames, {})
    check(([r["seconds"] for r in rings], longest), ([], 290), ([300, 300], 300))


def test_queue(tmp_path):
    net = network(tmp_path)
    frames = [(t, {"v": car("d_0"), "w": car("d_0", 91)}) for t in range(0, 301, 10)]
    result = stuck.find_stuck(net, frames, {}, lambda v: (5, 2), [], 300)
    assert result["queue"] == (2, "d", 0)
    assert result["groups"][0]["queued"] == 1
    assert result["groups"][0]["cars"] == ["v"]


@bug("stuck.py:286-289 substitutes trip departure for unknown later road entry")
def test_late_record(tmp_path):
    frames = [(t, {"v": car("d_0")}) for t in range(100, 401, 10)]
    routes = {"v": (list("abcd"), [], 0)}
    result = stuck.find_stuck(network(tmp_path), frames, routes, lambda v: (5, 2), [], 300)
    check(result["groups"][0]["on_road_since"], None, 0)


def test_window_and_loss():
    assert choke.window_length(120) == 360
    place = dict(passed=[t for t in range(0, 600, 15)] + list(range(600, 1501, 30)),
                 wait=[(0, 1500, "b")] * 2, all={"b": 2})
    result = choke.judge(place, 1, 0, 300, 1500)
    assert result["windows"] == [20, 20, 10, 10, 10]
    assert choke.worst_stretch(result, 300)["status"] == "FAIL"
    place["wait"][0] = (0, 1499, "b")
    assert choke.worst_stretch(choke.judge(place, 1, 0, 300, 1500), 300)["status"] == "ALERT"


@bug("choke.py:587-594 uses last timestamp as exclusive end, losing a complete final window")
def test_last_window(tmp_path):
    folder = run_folder(tmp_path / "run", 7, 300)
    result = choke.check_choke(folder, network(tmp_path), [folder / "routes.xml"])
    if result["status"] == "INCONCLUSIVE":
        assert "shorter than one window" in result["lines"][0]
    check(result["status"], "PASS", "INCONCLUSIVE")


@bug("choke.py:119-124 advances only one road on entering any internal lane")
def test_skipped_road(tmp_path, monkeypatch):
    frames = [(0, {"v": (99, 0, 90, 6, "a_0", 99)}),
              (1, {"v": (105, 0, 90, 6, ":b_0_0", 1)})]
    monkeypatch.setattr(runfiles, "positions", lambda d: frames)
    cars = {"v": dict(depart=0, left=[], roads=list("abcd"))}
    choke.times_from_positions(tmp_path, cars)
    check(cars["v"]["left"], [1, 1], [1])


def accounts(folder, trips, log="", jumps=0):
    routes = folder / "routes.xml"
    routes.write_text('<routes><trip id="a" depart="0"/><trip id="b" depart="0"/>'
                      '<trip id="future" depart="10"/></routes>')
    (folder / "summary.xml").write_text('<!--<tripinfo-output.write-unfinished value="true"/>-->'
        '<summary>' + "".join(f'<step time="{t}" inserted="1" waiting="1" running="1" ended="0" '
                             f'arrived="0" teleports="{jumps}"/>' for t in range(2)) + '</summary>')
    (folder / "tripinfo.xml").write_text("<trips>" + trips + "</trips>")
    (folder / "sumo.log").write_text(log)
    return accounting.check_accounting(folder, [routes])


def test_outside_and_missing(tmp_path):
    row = '<tripinfo id="a" depart="0" arrival="-1"/>'
    result = accounts(tmp_path, row)
    assert result["status"] == "PASS"
    assert result["data"]["scheduled"] == 2 and result["data"]["waiting_outside"] == 1
    assert accounts(tmp_path, row * 2)["status"] == "FAIL"
    (tmp_path / "sumo.log").unlink()
    assert accounting.check_accounting(tmp_path, [])["status"] == "INCONCLUSIVE"


@bug("accounting.py:52,80 checks membership but not whether this ID was due")
def test_future_replaces_missing(tmp_path):
    r = accounts(tmp_path, '<tripinfo id="future" depart="0" arrival="-1"/>')
    require_refusal(r["status"])


@bug("accounting.py:76-89 allows the lag but leaves a teleport finish in driving")
def test_last_teleport(tmp_path):
    r = accounts(tmp_path, '<tripinfo id="a" depart="0" arrival="1" vaporized="teleport"/>',
                 "Teleporting vehicle 'a'; waited too long (jam), time=0.00\n", 1)
    d = r["data"]
    assert r["status"] == "PASS" and d["entered"] == d["teleports"] == 1
    check((d["finished"], d["finished_by_teleport"], d["driving"]), (1, 1, 0), (0, 1, 1))


def test_map_checks(tmp_path):
    net = network(tmp_path)
    link = net.links[0]
    link.update(tl="a", li=0)
    net.programs = [dict(tl="a", program="0", phases=[dict(state=s, next=[]) for s in "rG"])]
    assert "no-yellow" in {x["kind"] for x in signals.find_conflicts(net)}  # last to first
    net.programs[0]["phases"].pop()
    assert run_checks.check_signals(net)["status"] == "FAIL"
    turns = {("a", "b"): [(0, 0)], ("b", "c"): [(2, 0), (1, 1)], ("c", "d"): [(1, 0)]}
    assert shortlanes.changes_needed(turns, list("abcd")) == 1


@bug("signals.py:52-56 a controlled link without any program goes unchecked")
def test_missing_program(tmp_path):
    net = network(tmp_path)
    net.links[0].update(tl="a", li=0)
    require_refusal(run_checks.check_signals(net)["status"])


def test_depth_and_pairs():
    finder = overlaps.Finder(lambda v: (5, 2))
    for t in range(2):
        finder.step(t, {"a": (0, 0, 90, 0, "a_0"), "b": (4, 0, 90, 0, "a_0")})
    assert list(finder.pairs()) == [("a", "b")]
    assert finder.pairs()["a", "b"]["depth"] == pytest.approx(1)
    assert not finder.between_steps()


@bug("overlaps.py:342-344 accepts an unconfigured collision list")
def test_missing_collision_settings(tmp_path):
    (tmp_path / "collisions.xml").write_text("<collisions/>")
    (tmp_path / "fcd.xml").write_text('<fcd-export>\n<timestep time="0"/>\n</fcd-export>\n')
    r = overlaps.check_overlaps(tmp_path, [], network(tmp_path))
    require_refusal(r["status"])


@bug("runfiles.py:129-140 reuses speed and position columns when attribute order changes")
def test_position_order(tmp_path):
    (tmp_path / "fcd.xml").write_text(
        '<fcd-export>\n<timestep time="0">\n'
        '<vehicle id="a" x="0" y="0" angle="0" speed="0" pos="80" lane="a_0"/>\n'
        '<vehicle id="b" x="0" y="0" angle="0" pos="90" speed="0" lane="a_0"/>\n'
        '</timestep>\n</fcd-export>\n')
    _, cars = next(runfiles.frames(tmp_path))
    check((cars["b"]["speed"], cars["b"]["pos"]), (0, 90), (90, 0))


@bug("run_checks.py:84 zip stops after three seeds even with four requested simulations")
def test_extra_run(monkeypatch):
    ran = []
    monkeypatch.setattr(runfiles, "simulate", lambda d, *args: ran.append(d))
    checked = []

    def record_check(net, routes, dirs, *args):
        checked.extend(dirs)
        return [dict(status="PASS", check="stub", lines=[])]

    monkeypatch.setattr(run_checks, "run_all", record_check)
    code = run_checks.main(["--simulate", "--net", "net", "--routes", "trips",
                            "--run-dir", "a", "--run-dir", "b", "--run-dir", "c", "--run-dir", "d"])
    if code == 0:
        assert checked == list("abcd")
        check(ran, checked, list("abc"))


@bug("service.py:274-279 treats unknown paths of waiting trips as zero demand")
def test_unknown_demand(tmp_path):
    folder = run_folder(tmp_path / "run", 7, 2)
    (folder / "routes.xml").write_text("<routes>" + "".join(
        f'<trip id="{i}" depart="0" from="a" to="b"/>' for i in range(10)) + "</routes>")
    (folder / "vehroutes.xml").write_text('<!--<vehroute-output.write-unfinished value="true"/>--><routes/>')
    (folder / "fcd.xml").write_text('<fcd-export>\n<timestep time="0"/>\n<timestep time="1"/>\n</fcd-export>\n')
    result = service.check_service(network(tmp_path), [folder], [str(folder / "routes.xml")], junctions={"a"})
    if result["status"] == "PASS":
        row = result["data"]["turns"][0]
        assert (row["scheduled"], row["verdict"]) == (0, "NOT DEMANDED")
    require_refusal(result["status"])


def test_recorded_exit_times(tmp_path):
    # All three road exits recorded in the same second.
    folder = run_folder(tmp_path / "test", 42, 2)
    (folder / "vehroutes.xml").write_text(
        '<!--<vehroute-output.write-unfinished value="true"/><vehroute-output.exit-times value="true"/>-->'
        '<routes><vehicle id="0" depart="0"><route edges="a b c d" exitTimes="1 1 1 -1"/></vehicle></routes>')
    cars, timed = choke.read_cars(folder, [folder / "routes.xml"])
    assert timed and cars["0"]["left"] == [1, 1, 1]
    assert cars["1"]["depart"] is None


def test_service_green_and_exit(tmp_path):
    net = network(tmp_path)
    net.links[0].update(tl="J", li=0)
    frames = [(t, {"v": car("a_0"), "w": car("b_0", 1)}) for t in range(300)]
    lights = {t: {"J": "G" if 0 <= t % 50 < 20 else "r"} for t in range(300)}
    rows, _, _ = service.measure(net, frames, lights, {"v": ["a", "b"]}, service.turns_of(net, {"a"}))
    row = rows["a", "b"]
    assert row["exit_share"] == 1 and row["waiting"] == 120
    assert service.judge([row], 10, False) == ("INCONCLUSIVE exit blocked", [0], [3])
    del lights[299]
    with pytest.raises(runfiles.Missing):
        service.measure(net, frames, lights, {"v": ["a", "b"]}, service.turns_of(net, {"a"}))


@bug("overlaps.py:361 prints the upper depth as the middle of two pairs")
def test_middle_depth(tmp_path, monkeypatch):
    pairs = {pair: dict(time=0, lane="a_0", clip=False, depth=d)
             for pair, d in [(("a", "b"), 0.5), (("c", "d"), 1.5)]}
    monkeypatch.setattr(overlaps, "from_positions", lambda *args: (pairs, {}, {}))
    (tmp_path / "collisions.xml").write_text("<collisions/>")
    r = overlaps.check_overlaps(tmp_path)
    line = next(line for line in r["lines"] if "middle " in line)
    check(line.split("middle ")[1].split(" m")[0], "1.00", "1.50")


def test_aggregate():
    assert run_checks.overall([{"status": s} for s in ("PASS", "INCONCLUSIVE")]) == "INCONCLUSIVE"
    assert run_checks.overall([{"status": s} for s in ("INCONCLUSIVE", "FAIL")]) == "FAIL"


@bug("run_checks.py:62-64 gives PASS with no results")
def test_empty_results():
    require_refusal(run_checks.overall([]))


@pytest.fixture
def invisible(tmp_path):
    # One known entrant is running throughout. Every position sample is empty.
    folder = tmp_path / "invisible"
    folder.mkdir()
    routes = '<routes><vehicle id="v" depart="0"><route edges="a b"/></vehicle></routes>'
    (folder / "routes.xml").write_text(routes)
    (folder / "vehroutes.xml").write_text('<!--<vehroute-output.write-unfinished value="true"/>-->' + routes)
    (folder / "summary.xml").write_text('<summary>' + ''.join(
        f'<step time="{t}" running="1" inserted="1"/>' for t in range(401)) + '</summary>')
    (folder / "fcd.xml").write_text('<fcd-export>\n' + ''.join(
        f'<timestep time="{t}"/>\n' for t in range(401)) + '</fcd-export>\n')
    return folder, network(tmp_path), [folder / "routes.xml"]


@bug("gridlock.py:233-263 accepts empty frames while summary has running cars")
def test_invisible_ring(invisible):
    require_refusal(gridlock.check_gridlock(*invisible)["status"])


@bug("stuck.py:327-331,367-371 checks duration but misses absent vehicles")
def test_invisible_queue(invisible):
    require_refusal(stuck.check_stuck(*invisible)["status"])


@bug("choke.py:278-281,598-616 skips outside queues for trips with unknown paths")
def test_outside_only(tmp_path):
    # Both cars remain outside a one-lane entrance for two complete windows.
    trips = tmp_path / "routes.xml"
    trips.write_text('<routes><trip id="v" depart="0" from="a" to="b"/>'
                     '<trip id="w" depart="0" from="a" to="b"/></routes>')
    (tmp_path / "vehroutes.xml").write_text('<!--<vehroute-output.write-unfinished value="true"/>'
                                           '<vehroute-output.exit-times value="true"/>--><routes/>')
    (tmp_path / "summary.xml").write_text('<summary>' + ''.join(
        f'<step time="{t}" waiting="2" inserted="0" running="0"/>' for t in range(901)) + '</summary>')
    r = choke.check_choke(tmp_path, network(tmp_path), [trips])
    if r["status"] == "PASS":
        assert r["data"]["waited"] == 0
        assert "no lasting queues" in r["lines"]
    require_refusal(r["status"])


def test_local_starter(tmp_path):
    # Both cars stand on d, but only one crossed from c.
    routes = {"inbound": (["c", "d"], [1], 0), "local": (["d"], [], 10)}
    frames = [(0, {"inbound": car("c_0", 1, 12)})]
    pos = 9
    for t in range(1, 11):
        speed = max(0, 12 - 2 * (t - 1))
        if t > 1:
            pos += speed
        frames.append((t, {"inbound": car("d_0", pos, speed)}))
    frames[-1][1]["local"] = car("d_0", 5)
    net = network(tmp_path)
    peak = stuck.find_stuck(net, frames[::10], routes, lambda v: (5, 2), [], 300)["queue"]
    assert peak == (2, "d", 10)
    seen, _, _ = service.measure(net, frames, {}, {v: r[0] for v, r in routes.items()},
                                 service.turns_of(net, {"c"}))
    assert seen["c", "d"]["through"] == 1
    print("Peak stopped on d", peak[0], "through from c", seen["c", "d"]["through"])


def test_final_sample_control(tmp_path):
    folder = run_folder(tmp_path / "run", 7, 301)
    r = choke.check_choke(folder, network(tmp_path), [folder / "routes.xml"])
    assert r["status"] == "PASS" and r["data"]["waited"] == 0


def test_teleport_next_summary(tmp_path):
    trips = '<tripinfo id="a" depart="0" arrival="1" vaporized="teleport"/>'
    accounts(tmp_path, trips, "Teleporting vehicle 'a'; waited too long (jam), time=0.00\n", 1)
    summary = tmp_path / "summary.xml"
    summary.write_text(summary.read_text().replace("</summary>",
        '<step time="2" inserted="1" waiting="1" running="0" ended="1" arrived="1" teleports="1"/></summary>'))
    r = accounting.check_accounting(tmp_path, [tmp_path / "routes.xml"])
    d = r["data"]
    assert r["status"] == "PASS"
    assert (d["finished"], d["finished_by_teleport"], d["driving"]) == (1, 1, 0)


@bug("service.py:345-347 unequal run counts manufacture a loss alert with identical per-run flow")
def test_equal_flow_alert(tmp_path):
    r = compare(tmp_path, (1, 2, 3), (1, 2, 3, 4), crossings=10)
    if r["status"] == "PASS":
        assert r["data"]["turns"][0]["cars"] == [10, 10, 10]
        check(r["data"]["alerts"], [], ["ALERT a -> b: 30 cars through, unchanged version 40"])
    else:
        require_refusal(r["status"])


def test_crossing_at_300(tmp_path):
    frames = [(t, {"v": car("a_0")}) for t in range(300)]
    frames.append((300, {"v": car(":a_0_0", 1, 2)}))
    frames.extend((t, {}) for t in range(301, 600))
    row = watch(network(tmp_path), frames)["a", "b"]
    assert row["through"] == 1
    assert [(w["qs"], w["cars"]) for w in row["windows"]] == [(300, 0), (0, 1)]
    assert service.judge([row], 10, False)[1] == [0]
