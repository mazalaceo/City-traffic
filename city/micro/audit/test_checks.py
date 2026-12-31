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
from findings import check, require_refusal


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


def test_three_turns(tmp_path):
    seen = watch(network(tmp_path), [(0, {"v": car("a_0", speed=12)}),
                                     (1, {"v": car("d_0", 1, 12)})])
    check([seen[a, b]["through"] for a, b in ("ab", "bc", "cd")], [1, 1, 1], [1, 0, 0])


def test_separate_stops(tmp_path):
    frames = [(t, {"v": car("a_0", pos, speed)}) for t, (pos, speed) in
              enumerate([(95, 0), (96, 1), (98, 2), (98, 0)])]
    wait = watch(network(tmp_path), frames)["a", "b"]["max_wait"]
    assert wait == 0


def test_creeping_is_still_waiting(tmp_path):
    """Hand answer: at the front from second 0 to 4, having moved only 1 m in between."""
    frames = [(t, {"v": car("a_0", pos, speed)}) for t, (pos, speed) in
              enumerate([(96, 0), (96, 0), (97, 1), (97, 0), (97, 0)])]
    assert watch(network(tmp_path), frames)["a", "b"]["max_wait"] == 4


def test_half_window(tmp_path):
    frames = [(t, {"v": car("a_0")}) for t in range(150)]
    row = watch(network(tmp_path), frames)["a", "b"]
    check(service.judge([row], 10, False)[2], [0], [1.875])


def run_folder(folder, seed, duration=300, crossings=4, count=10):
    folder.mkdir()
    files = {"seed": seed, "vehroute-output.write-unfinished": "true",
             "tripinfo-output.write-unfinished": "true"}
    head = "<!--" + "".join(f'<{k} value="{v}"/>' for k, v in files.items()) + "-->"
    routes = "<routes>" + "".join(
        f'<vehicle id="{i}" depart="{i}"><route edges="a b"/></vehicle>' for i in range(count)) + "</routes>"
    (folder / "routes.xml").write_text(routes)
    (folder / "vehroutes.xml").write_text(head + routes)
    steps = []
    for t in range(duration):
        entered = min(t + 1, count)
        ended = sum(t > 200 + v * 10 for v in range(min(crossings, count)))
        steps.append(f'<step time="{t}" running="{entered - ended}" inserted="{entered}" waiting="0"/>')
    (folder / "summary.xml").write_text(head + "<summary>" + "".join(steps) + "</summary>")
    with (folder / "fcd.xml").open("w") as f:
        f.write("<fcd-export>\n")
        for t in range(duration):
            f.write(f'<timestep time="{t}">\n')
            for v in range(min(t+1, count)):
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


@pytest.mark.parametrize("new,old", [((7, 7, 7), ()), ((1, 2, 3), (4, 5, 6)), ((1, 2, 3), (1,))])
def test_seed_checks(tmp_path, new, old):
    require_refusal(compare(tmp_path, new, old)["status"])


def test_short_recording(tmp_path):
    folder = run_folder(tmp_path / "run", 7, 301)
    (folder / "fcd.xml").write_text("<fcd-export>\n" + "".join(
        f'<timestep time="{t}"/>\n' for t in range(10, 301, 10)) + "</fcd-export>\n")
    result = gridlock.check_gridlock(folder, network(tmp_path), [folder / "routes.xml"])
    check(result["status"], "INCONCLUSIVE", "PASS")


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


def test_last_window(tmp_path):
    folder = run_folder(tmp_path / "run", 7, 300)
    result = choke.check_choke(folder, network(tmp_path), [folder / "routes.xml"])
    assert result["status"] == "PASS"


def test_skipped_road(tmp_path, monkeypatch):
    frames = [(0, {"v": (99, 0, 90, 6, "a_0", 99)}),
              (1, {"v": (105, 0, 90, 6, ":b_0_0", 1)})]
    monkeypatch.setattr(runfiles, "positions", lambda d: frames)
    cars = {"v": dict(depart=0, left=[], roads=list("abcd"))}
    # The junction id alone cannot identify the road just left.
    (tmp_path / "fcd.xml").write_text("<fcd-export/>")
    with pytest.raises(runfiles.Missing, match="need the net"):
        choke.times_from_positions(tmp_path, cars)
    choke.times_from_positions(tmp_path, cars, network(tmp_path))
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


def test_future_replaces_missing(tmp_path):
    r = accounts(tmp_path, '<tripinfo id="future" depart="0" arrival="-1"/>')
    assert r["status"] == "FAIL"
    assert any("future entered" in line for line in r["lines"])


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


def test_missing_program(tmp_path):
    net = network(tmp_path)
    net.links[0].update(tl="a", li=0)
    r = run_checks.check_signals(net)
    assert r["status"] == "FAIL"
    assert r["data"]["found"][0]["kind"] == "missing-program"
    net.programs = [dict(tl="a", program="0", phases=[dict(state="G", next=[])])]
    assert run_checks.check_signals(net)["status"] == "PASS"


def test_depth_and_pairs():
    finder = overlaps.Finder(lambda v: (5, 2))
    for t in range(2):
        finder.step(t, {"a": (0, 0, 90, 0, "a_0"), "b": (4, 0, 90, 0, "a_0")})
    assert list(finder.pairs()) == [("a", "b")]
    assert finder.pairs()["a", "b"]["depth"] == pytest.approx(1)
    assert not finder.between_steps()


def test_missing_collision_settings(tmp_path):
    (tmp_path / "collisions.xml").write_text("<collisions/>")
    (tmp_path / "fcd.xml").write_text('<fcd-export>\n<timestep time="0"/>\n</fcd-export>\n')
    r = overlaps.check_overlaps(tmp_path, [], network(tmp_path))
    require_refusal(r["status"])


def test_position_order(tmp_path):
    (tmp_path / "fcd.xml").write_text(
        '<fcd-export>\n<timestep time="0">\n'
        '<vehicle id="a" x="0" y="0" angle="0" speed="0" pos="80" lane="a_0"/>\n'
        '<vehicle id="b" x="0" y="0" angle="0" pos="90" speed="0" lane="a_0"/>\n'
        '</timestep>\n</fcd-export>\n')
    _, cars = next(runfiles.frames(tmp_path))
    check((cars["b"]["speed"], cars["b"]["pos"]), (0, 90), (90, 0))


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
    assert code == 2 and not ran and not checked


def test_unknown_demand(tmp_path):
    folder = run_folder(tmp_path / "run", 7, 2, count=0)
    summary = folder / "summary.xml"
    summary.write_text(summary.read_text().replace('waiting="0"', 'waiting="10"'))
    (folder / "routes.xml").write_text("<routes>" + "".join(
        f'<trip id="{i}" depart="0" from="a" to="b"/>' for i in range(10)) + "</routes>")
    (folder / "vehroutes.xml").write_text('<!--<vehroute-output.write-unfinished value="true"/>--><routes/>')
    (folder / "fcd.xml").write_text('<fcd-export>\n<timestep time="0"/>\n<timestep time="1"/>\n</fcd-export>\n')
    result = service.check_service(network(tmp_path), [folder], [str(folder / "routes.xml")], junctions={"a"})
    assert result["status"] == "INCONCLUSIVE"
    assert "unknown turn demand" in result["lines"][0]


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


def test_middle_depth(tmp_path, monkeypatch):
    pairs = {pair: dict(time=0, lane="a_0", clip=False, depth=d)
             for pair, d in [(("a", "b"), 0.5), (("c", "d"), 1.5)]}
    monkeypatch.setattr(overlaps, "from_positions", lambda *args: (pairs, {}, {}))
    (tmp_path / "collisions.xml").write_text("<collisions/>")
    r = overlaps.check_overlaps(tmp_path)
    assert r["status"] == "FAIL"
    assert (r["data"]["overlaps"], r["data"]["deepest_m"]) == (2, 1.5)
    line = next(line for line in r["lines"] if "middle " in line)
    check(line.split("middle ")[1].split(" m")[0], "1.00", "1.50")


def test_aggregate():
    assert run_checks.overall([{"status": s} for s in ("PASS", "INCONCLUSIVE")]) == "INCONCLUSIVE"
    assert run_checks.overall([{"status": s} for s in ("INCONCLUSIVE", "FAIL")]) == "FAIL"


def test_empty_results():
    assert run_checks.overall([]) == "INCONCLUSIVE"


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


def test_invisible_ring(invisible):
    r = gridlock.check_gridlock(*invisible)
    assert r["status"] == "INCONCLUSIVE" and "0 positions but 1 cars running" in r["lines"][0]


def test_invisible_queue(invisible):
    r = stuck.check_stuck(*invisible)
    assert r["status"] == "INCONCLUSIVE" and "0 positions but 1 cars running" in r["lines"][0]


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
    assert r["status"] == "INCONCLUSIVE"
    assert "unknown turns" in r["lines"][0] and "'a': 2" in r["lines"][0]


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


def test_equal_flow_alert(tmp_path):
    r = compare(tmp_path, (1, 2, 3), (1, 2, 3, 4), crossings=10)
    assert r["status"] == "INCONCLUSIVE"
    assert "control run" in r["lines"][0] and not r["data"].get("alerts")


def test_crossing_at_300(tmp_path):
    frames = [(t, {"v": car("a_0")}) for t in range(300)]
    frames.append((300, {"v": car(":a_0_0", 1, 2)}))
    frames.extend((t, {}) for t in range(301, 600))
    row = watch(network(tmp_path), frames)["a", "b"]
    assert row["through"] == 1
    assert [(w["qs"], w["cars"]) for w in row["windows"]] == [(300, 0), (0, 1)]
    assert service.judge([row], 10, False)[1] == [0]


def test_short_turns_inside_and_out(tmp_path):
    net = network(tmp_path)
    frames = [(i, {"v": car(lane, 1, 10)}) for i, lane in
              enumerate(["a_0", ":c_0_0", "d_0", "d_0"])]
    rows, last, _ = service.measure(net, frames, {}, {"v": list("abcd")}, service.turns_of(net, {"b", "c"}))
    assert last == {"b": 1, "c": 1}
    assert [r["through"] for r in rows.values()] == [1, 1]
    assert all(not r["windows"] for r in rows.values())


def test_split_turn(tmp_path):
    net = network(tmp_path)
    net.links[0]["chain"].append(":a_1_0")
    frames = [(i, {"v": car(lane, 1, 6)}) for i, lane in
              enumerate(["a_0", ":a_0_0", ":a_1_0", "b_0"])]
    rows, last, _ = service.measure(net, frames, {}, {"v": list("abcd")}, service.turns_of(net, {"a"}))
    assert last == {"a": 2}
    assert rows["a", "b"]["through"] == 1


def test_car_disappears(tmp_path):
    seen = watch(network(tmp_path), [(0, {"v": car("a_0")}), (1, {}), (2, {"v": car("d_0")})])
    assert not any(r["through"] for r in seen.values())


@pytest.mark.parametrize("skip", [None, 200, 400])
def test_visible_or_gap(invisible, skip):
    folder, net, routes = invisible
    with (folder / "fcd.xml").open("w") as f:
        f.write("<fcd-export>\n")
        for t in range(401):
            if t != skip:
                f.write(f'<timestep time="{t}">\n<vehicle id="v" x="1" y="0" speed="1" '
                        f'angle="90" lane="a_0" pos="{t % 100}"/>\n</timestep>\n')
        f.write("</fcd-export>\n")
    for test in (gridlock.check_gridlock, stuck.check_stuck):
        assert test(folder, net, routes)["status"] == ("PASS" if skip is None else "INCONCLUSIVE")


def test_replacements(tmp_path, monkeypatch):
    def partner(self, v, cars, *args):
        line = list(cars)
        return line[(line.index(v) + 1) % len(line)]

    monkeypatch.setattr(gridlock.Paths, "blocker", partner)
    frames = [(t, {v: car("a_0", 90 - i * 8) for i, v in enumerate(["a", "b", str(t)])})
              for t in range(0, 301, 10)]
    rings, longest = gridlock.find_rings(network(tmp_path), frames, {})
    assert longest == 0 and len(rings) == 1
    assert rings[0]["seconds"] == 0 and rings[0]["place_seconds"] == 300
    frames[15] = (150, {})
    assert not gridlock.find_rings(network(tmp_path), frames, {})[0]


def test_empty_road(invisible):
    folder, net, routes = invisible
    path = folder / "summary.xml"
    path.write_text(path.read_text().replace('running="1"', 'running="0"'))
    for test in (gridlock.check_gridlock, stuck.check_stuck):
        assert test(folder, net, routes)["status"] == "PASS"


@pytest.mark.parametrize("change", ["seed", "duration", "depart", "vehicle", "path", "short"])
def test_control_evidence(tmp_path, change):
    net = network(tmp_path)
    new = [run_folder(tmp_path / str(s), s) for s in (1, 2, 3)]
    base = [run_folder(tmp_path / f"old{s}", s, 301 if s == 2 and change == "duration" else 300)
            for s in (1, 2, 3)]
    if change == "seed":
        path = base[1] / "summary.xml"
        path.write_text(path.read_text().replace('<seed value="2"/>', ''))
    elif change == "short":
        path = base[1] / "fcd.xml"
        path.write_text(path.read_text().split('<timestep time="299">')[0] + "</fcd-export>\n")
    elif change != "duration":
        path = base[1] / "routes.xml"
        old, new_text = {"depart": ('depart="0"', 'depart="1"'), "vehicle": ('id="0"', 'id="new"'),
                         "path": ('edges="a b"', 'edges="a b c"')}[change]
        path.write_text(path.read_text().replace(old, new_text, 1))
    r = service.check_service(net, new, [str(new[0] / "routes.xml")], base,
                              control_routes=[[str(d / "routes.xml")] for d in base], junctions={"a"})
    assert r["status"] == "INCONCLUSIVE"


def test_all_turns_known(tmp_path):
    net = network(tmp_path)
    folder = run_folder(tmp_path / "run", 7, 2, count=1)
    path = folder / "routes.xml"
    path.write_text('<routes><trip id="0" depart="0" from="a" to="b"/>'
                    '<trip id="future" depart="10" from="a" to="b"/></routes>')
    r = service.check_service(net, [folder], [str(path)], junctions={"a"})
    assert r["status"] == "PASS" and r["data"]["turns"][0]["scheduled"] == 1


def test_early_entry(tmp_path):
    accounts(tmp_path, '<tripinfo id="a" depart="0" arrival="-1"/>')
    path = tmp_path / "routes.xml"
    path.write_text(path.read_text().replace('id="a" depart="0"', 'id="a" depart="1"'))
    summary = tmp_path / "summary.xml"
    summary.write_text(summary.read_text().replace('waiting="1"', 'waiting="0"', 1))
    assert accounting.check_accounting(tmp_path, [path])["status"] == "FAIL"


@pytest.mark.parametrize("last, expected", [(290, "INCONCLUSIVE"), (300, "PASS")])
def test_ring_elapsed_time(invisible, last, expected):
    folder, net, routes = invisible
    (folder / "summary.xml").write_text('<summary>' + ''.join(
        f'<step time="{t}" running="0"/>' for t in range(last + 1)) + '</summary>')
    (folder / "fcd.xml").write_text('<fcd-export>\n' + ''.join(
        f'<timestep time="{t}"/>\n' for t in range(0, last + 1, 10)) + '</fcd-export>\n')
    assert gridlock.check_gridlock(folder, net, routes)["status"] == expected


def test_last_window_gap(tmp_path):
    folder = run_folder(tmp_path / "run", 7)
    path = folder / "fcd.xml"
    path.write_text(path.read_text().split('<timestep time="299">')[0] + "</fcd-export>\n")
    r = choke.check_choke(folder, network(tmp_path), [folder / "routes.xml"])
    assert r["status"] == "INCONCLUSIVE"


def test_service_complete_window(tmp_path):
    net = network(tmp_path)
    frames = [(t, {"v": car("a_0")}) for t in range(150, 750)]
    row = watch(net, frames)["a", "b"]
    assert service.judge([row], 10, False)[2] == [3.75]
    assert row["max_wait"] == 599


@pytest.mark.parametrize("road, exits, entry", [("a", [], 0), ("d", [10, 20, 30], 30), ("d", [10, 20, -1], None)])
def test_known_entry(tmp_path, road, exits, entry):
    frames = [(t, {"v": car(road + "_0")}) for t in range(100, 401, 10)]
    result = stuck.find_stuck(network(tmp_path), frames, {"v": (list("abcd"), exits, 0)}, lambda v: (5, 2), [], 300)
    assert result["groups"][0]["on_road_since"] == entry


def test_positions_and_collision_evidence(invisible):
    folder, net, routes = invisible
    collisions = folder / "collisions.xml"
    head = '<!--<collision.action value="warn"/><collision.check-junctions value="true"/>-->'
    collisions.write_text(head + "<collisions/>")
    assert overlaps.check_overlaps(folder, routes, net)["status"] == "INCONCLUSIVE"
    summary = folder / "summary.xml"
    summary.write_text(summary.read_text().replace('running="1"', 'running="0"'))
    assert overlaps.check_overlaps(folder, routes, net)["status"] == "PASS"
    collisions.write_text("<collisions/>")
    assert overlaps.check_overlaps(folder, routes, net)["status"] == "INCONCLUSIVE"


def test_outside_known_routes(tmp_path):
    folder = run_folder(tmp_path / "run", 7)
    path = folder / "vehroutes.xml"
    path.write_text('<!--<vehroute-output.write-unfinished value="true"/>'
                    '<vehroute-output.exit-times value="true"/>--><routes/>')
    (folder / "summary.xml").write_text('<summary>' + ''.join(
        f'<step time="{t}" waiting="{min(10, t+1)}" running="0"/>' for t in range(900)) + '</summary>')
    r = choke.check_choke(folder, network(tmp_path), [folder / "routes.xml"])
    assert r["status"] == "INCONCLUSIVE" and r["data"]["waited"] == 1


def test_seeds_with_different_exposure(tmp_path):
    dirs = [run_folder(tmp_path / str(s), s, 300 if s != 3 else 301) for s in (1, 2, 3)]
    r = service.check_service(network(tmp_path), dirs, [str(dirs[0] / "routes.xml")], junctions={"a"})
    assert r["status"] == "INCONCLUSIVE"


def test_waiting_ids(tmp_path):
    row = '<tripinfo id="a" depart="0" arrival="-1"/>'
    waiting = '<tripinfo id="b" depart="-1" arrival="-1"/>'
    assert accounts(tmp_path, row + waiting)["status"] == "PASS"
    assert accounts(tmp_path, row + waiting.replace('id="b"', 'id="future"'))["status"] == "FAIL"


def test_queued_credit_only_where_seen(tmp_path):
    net = network(tmp_path)
    frames = [(t, {"v": car("a_0")}) for t in range(200)]
    frames += [(t, {"v": car("d_0", 1, 12)}) for t in range(200, 300)]
    rows = watch(net, frames)
    assert [r["through"] for r in rows.values()] == [1, 1, 1]
    assert [sum(w["cars"] for w in r["windows"]) for r in rows.values()] == [1, 0, 0]


def test_skipped_road_gap(tmp_path, monkeypatch):
    frames = [(0, {"v": (99, 0, 90, 6, "a_0", 99)}), (1, {}),
              (2, {"v": (105, 0, 90, 6, ":b_0_0", 1)})]
    monkeypatch.setattr(runfiles, "positions", lambda d: frames)
    cars = {"v": dict(depart=0, left=[], roads=list("abcd"))}
    with pytest.raises(runfiles.Missing):
        choke.times_from_positions(tmp_path, cars, network(tmp_path))


@pytest.mark.parametrize("check", ["service", "choke"])
def test_missing_running_totals(tmp_path, check):
    net = network(tmp_path)
    folder = run_folder(tmp_path / "run", 7, count=1)
    path = folder / "summary.xml"
    path.write_text(path.read_text().replace("running=", "unknown="))
    routes = [str(folder / "routes.xml")]
    if check == "service":
        r = service.check_service(net, [folder], routes, junctions={"a"})
    else:
        r = choke.check_choke(folder, net, routes)
    assert r["status"] == "INCONCLUSIVE" and "running" in r["lines"][0]


@pytest.mark.parametrize("change", ["schedule", "seed", "position", "path"])
def test_mixed_service_files(tmp_path, change):
    folder = run_folder(tmp_path / "run", 7, count=1)
    routes = folder / "routes.xml"
    driven = folder / "vehroutes.xml"
    if change == "schedule":
        routes.write_text(routes.read_text().replace('id="0"', 'id="other"'))
    elif change == "seed":
        driven.write_text(driven.read_text().replace('seed value="7"', 'seed value="8"'))
    elif change == "position":
        path = folder / "fcd.xml"
        path.write_text('<!--<seed value="8"/>-->\n' + path.read_text())
    else:
        routes.write_text(routes.read_text().replace('edges="a b"', 'edges="a x"'))
    r = service.check_service(network(tmp_path), [folder], [str(routes)], junctions={"a"})
    assert r["status"] == "INCONCLUSIVE"
    reason = {"schedule": "schedule", "path": "unknown road"}.get(change, "seed")
    assert reason in r["lines"][0]


def test_shared_route_paths(tmp_path):
    paths = [tmp_path / "a.xml", tmp_path / "b.xml"]
    assert runfiles.per_run(paths, 3) == [paths, paths, paths]


def test_different_stop_lines(tmp_path):
    frames = [(0, {"v": car("a_0")}), (1, {"v": car("b_0", 1)})]
    assert watch(network(tmp_path), frames)["b", "c"]["max_wait"] == 0


def test_incomplete_light_state(tmp_path):
    net = network(tmp_path)
    net.links[0].update(tl="J", li=1)
    watch_frames = [(0, {"v": car("a_0")})]
    with pytest.raises(runfiles.Missing):
        service.measure(net, watch_frames, {0: {"J": "r"}}, {"v": ["a", "b"]}, service.turns_of(net, {"a"}))


@pytest.mark.parametrize("new_lane", ["a_0", "d_0"])
def test_jam_place(tmp_path, monkeypatch, new_lane):
    def partner(self, v, cars, *args):
        return next(u for u in cars if u != v)

    monkeypatch.setattr(gridlock.Paths, "blocker", partner)
    looks = range(0, 301, 10)
    routes = '<routes><vehicle id="front" depart="0"><route edges="a"/></vehicle>' + ''.join(
        f'<vehicle id="{t}" depart="{t}"><route edges="{new_lane[0] if t == 300 else "a"}"/></vehicle>'
        for t in looks) + '</routes>'
    (tmp_path / "routes.xml").write_text(routes)
    (tmp_path / "vehroutes.xml").write_text('<!--<vehroute-output.write-unfinished value="true"/>-->' + routes)
    (tmp_path / "summary.xml").write_text('<summary>' + ''.join(
        f'<step time="{t}" running="2"/>' for t in range(301)) + '</summary>')
    (tmp_path / "fcd.xml").write_text('<fcd-export>\n' + ''.join(
        f'<timestep time="{t}">\n'
        '<vehicle id="front" x="99" y="0" speed="0" angle="90" lane="a_0" pos="99"/>\n'
        f'<vehicle id="{t}" x="91" y="0" speed="0" angle="90" lane="{new_lane if t == 300 else "a_0"}" pos="91"/>\n'
        '</timestep>\n' for t in looks) + '</fcd-export>\n')
    r = gridlock.check_gridlock(tmp_path, network(tmp_path), [tmp_path / "routes.xml"])
    assert r["data"]["longest"] == 0
    if new_lane == "a_0":
        assert r["status"] == "FAIL"
        assert r["data"]["rings"][0]["place_seconds"] == 300
    else:
        assert r["status"] == "PASS" and not r["data"]["rings"]


@pytest.mark.parametrize("fields", ['depart="0"', 'arrival="-1"', 'depart="nan" arrival="-1"',
                                   'depart="0" arrival="nan"'])
def test_unreadable_trip_times(tmp_path, fields):
    r = accounts(tmp_path, f'<tripinfo id="a" {fields}/>')
    assert r["status"] == "INCONCLUSIVE" and "tripinfo" in r["lines"][0]


@pytest.mark.parametrize("change", ["late", "future", "normal"])
def test_outside_window(tmp_path, change):
    net = network(tmp_path)
    net.links.append(dict(net.links[0], to="c"))
    start = 295 if change == "late" else 0
    trips = tmp_path / "routes.xml"
    future = '<vehicle id="later" depart="999"><route edges="a c"/></vehicle>' if change == "future" else ""
    trips.write_text('<routes>' + ''.join(
        f'<vehicle id="{v}" depart="{start}"><route edges="a b"/></vehicle>' for v in "vw") + future + '</routes>')
    (tmp_path / "vehroutes.xml").write_text('<!--<vehroute-output.write-unfinished value="true"/>'
                                           '<vehroute-output.exit-times value="true"/>--><routes/>')
    (tmp_path / "summary.xml").write_text(f'<!--<begin value="{start}"/>--><summary>' + ''.join(
        f'<step time="{t}" waiting="2" inserted="0" running="0"/>' for t in range(start, start + 600)) + '</summary>')
    r = choke.check_choke(tmp_path, net, [trips])
    assert r["status"] == "INCONCLUSIVE" and r["data"]["waited"] == 1


def test_empty_program(tmp_path):
    net = network(tmp_path)
    net.links[0].update(tl="J", li=0)
    net.programs = [dict(tl="J", program="0", phases=[])]
    assert run_checks.check_signals(net)["status"] == "FAIL"


def test_repeated_road_entry(tmp_path):
    frames = [(t, {"v": car("b_0", 1)}) for t in range(100, 401, 10)]
    routes = {"v": (list("abcb"), [10, 20, 30], 0)}
    result = stuck.find_stuck(network(tmp_path), frames, routes, lambda v: (5, 2), [], 300)
    assert result["groups"][0]["on_road_since"] == 30


def test_rewired_circle(tmp_path, monkeypatch):
    def partner(self, v, cars, *args):
        return ("120" if cars[v]["pos"] == 0 else "201")[int(v)]

    monkeypatch.setattr(gridlock.Paths, "blocker", partner)
    frames = [(t, {str(i): car("a_0", int(t == 300)) for i in range(3)}) for t in range(0, 301, 10)]
    rings, longest = gridlock.find_rings(network(tmp_path), frames, {})
    assert longest == 290 and rings[0]["seconds"] == 0 and rings[0]["place_seconds"] == 300


def test_unknown_intermediate_road(tmp_path):
    net = network(tmp_path)
    frames = [(0, {"v": car("a_0")}), (1, {"v": car("d_0", 1)})]
    with pytest.raises(runfiles.Missing):
        service.measure(net, frames, {}, {"v": list("axd")}, service.turns_of(net, {"a"}))


def test_unknown_result():
    assert run_checks.overall([dict(status="PASS"), dict(status="unknown")]) == "INCONCLUSIVE"


def test_lane_change_inside_a_junction(tmp_path):
    """Seen in the corridor runs: a car on a two-lane turn moves to the other lane inside the junction.
    It is still one turn. Hand answer: one car through a -> b and one through b -> c."""
    net = network(tmp_path)
    first = net.links[0]
    net.lanes[":a_0_1"] = dict(net.lanes[":a_0_0"])
    net.links.append(dict(first, from_lane="a_1", chain=[":a_0_1"]))
    places = [car("a_0"), car(":a_0_0", 1, 1), car(":a_0_1", 1.5, 1), car("b_0", 1, 1), car("b_0", 2, 1),
              car("c_0", 1, 1), car("c_0", 1, 0)]
    seen = watch(net, [(t, {"v": place}) for t, place in enumerate(places)])
    assert seen["a", "b"]["through"] == 1 and seen["b", "c"]["through"] == 1

    (tmp_path / "fcd.xml").write_text("<fcd-export>\n" + "".join(
        f'<timestep time="{t}">\n<vehicle id="v" x="0" y="0" angle="90" speed="{p["speed"]}" pos="{p["pos"]}" '
        f'lane="{p["lane"]}"/>\n</timestep>\n' for t, p in enumerate(places)) + "</fcd-export>\n")
    cars = {"v": dict(depart=0, roads=list("abcd"), left=[])}
    choke.times_from_positions(tmp_path, cars, net)
    assert cars["v"]["left"] == [1, 5]
