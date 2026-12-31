import pytest

import runfiles
import service
from conftest import build, cross_roads, flow, set_program, write_routes
from netfile import Net
from service import check_service, judge

WE, SN = "w_in -> e_out", "s_in -> n_out"
SECONDS = 900


# ---------------- the rule on invented numbers -------------------------------------------------------

def seeds(cars, greens, perm=1600, n=12, qs=300, exit_share=0.0):
    """One invented seed: `cars` cars and `greens` greens spread over n five-minute windows."""
    return dict(exit_share=exit_share, windows=[
        dict(qs=qs, cars=cars // n + (i < cars % n), perm=perm / n, greens={(i, g) for g in range(greens // n)})
        for i in range(n)])


@pytest.mark.parametrize("per_seed, demand, jam, verdict", [
    ([seeds(90, 36)] * 3, 300, False, "ABOVE FLOOR"),
    ([seeds(0, 36)] * 3, 300, False, "SERVICE LOSS"),
    ([seeds(8, 36), seeds(11, 36), seeds(9, 36)], 300, False, "SERVICE LOSS"),
    ([seeds(17, 36), seeds(17, 36), seeds(17, 36)], 300, False, "INCONCLUSIVE near floor"),
    ([seeds(0, 36)] * 3, 4, False, "NOT DEMANDED"),
    ([seeds(0, 0, perm=100)] * 3, 300, False, "INCONCLUSIVE too little green"),
    ([seeds(0, 0, perm=0)] * 3, 300, False, "SERVICE LOSS signal"),
    ([seeds(0, 36, exit_share=.9)] * 3, 300, False, "INCONCLUSIVE exit blocked"),
    ([seeds(0, 36), seeds(90, 36), seeds(90, 36)], 300, False, "INCONCLUSIVE seeds differ"),
    ([seeds(45, 36)] * 3, 300, False, "ABOVE FLOOR"),
    ([seeds(0, 36)] * 3, 300, True, "INCONCLUSIVE jam"),
    ([seeds(0, 36)] * 2, 300, False, "INCONCLUSIVE needs 3 seeds"),
])
def test_rule(per_seed, demand, jam, verdict):
    assert judge(per_seed, demand, jam)[0] == verdict


# ---------------- real SUMO runs ---------------------------------------------------------------------

def states(net, we, sn):
    """State string with letter `we` for the west and east roads and `sn` for the south and north roads.
    A left turn that gets "G" is given "g" instead: it must wait for oncoming cars."""
    links = sorted(Net(net).links_of("C"), key=lambda k: k["li"])
    letters = [we if k["frm"] in ("w_in", "e_in") else sn for k in links]
    return "".join("g" if c == "G" and k["dir"] == "l" else c for c, k in zip(letters, links))


def scenario(folder, name, phases=None, per_hour=(900, 900), extra=(), runs=3, seconds=SECONDS):
    """A crossing with two busy straight streams.  Returns (net, run folders, route files)."""
    folder = folder / name
    folder.mkdir()
    net = cross_roads(folder)
    if phases is None:
        phases = [(30, states(net, "G", "r")), (3, states(net, "y", "r")),
                  (30, states(net, "r", "G")), (3, states(net, "r", "y"))]
    else:
        phases = [(d, states(net, a, b)) for d, a, b in phases]
    net = set_program(net, folder / "program.net.xml", "C", phases)
    routes = write_routes(folder / "r.rou.xml", flow("w", ["w_in", "e_out"], per_hour[0], seconds)
                          + flow("s", ["s_in", "n_out"], per_hour[1], seconds) + list(extra))
    dirs = []
    for seed in (42, 43, 44)[:runs]:
        dirs.append(str(folder / f"s{seed}"))
        runfiles.simulate(dirs[-1], net, [routes], seed, seconds)
    return net, dirs, [routes]


def turn(result, name):
    return next(t for t in result["data"]["turns"] if t["turn"] == name)


def test_working_junction_passes(tmp_path):
    net, dirs, routes = scenario(tmp_path, "ok")
    r = check_service(net, dirs, routes)
    assert r["status"] == "PASS", r["lines"]
    assert turn(r, WE)["verdict"] == "ABOVE FLOOR" and turn(r, WE)["floor"][0] >= 3


def test_one_seed_is_not_enough(tmp_path):
    net, dirs, routes = scenario(tmp_path, "ok", runs=1)
    assert check_service(net, dirs, routes)["status"] == "INCONCLUSIVE"


def test_turn_that_is_never_green_fails(tmp_path):
    control = scenario(tmp_path, "ok")
    net, dirs, routes = scenario(tmp_path, "bad", phases=[(30, "r", "G"), (3, "r", "y"), (30, "r", "r")], per_hour=(900, 900))
    r = check_service(net, dirs, routes, control_dirs=control[1], control_net=control[0], control_routes=control[2])
    assert r["status"] == "FAIL", r["lines"]
    assert turn(r, WE)["verdict"] == "SERVICE LOSS signal"
    assert turn(r, SN)["status"] == "PASS"
    assert any("cars through" in a for a in r["data"]["alerts"])          # the 10 % alert, on top


def test_turn_blocked_despite_many_greens_fails(tmp_path):
    """A car parked at the south stop line all run: the light turns green again and again, nobody gets through."""
    parked = ("parked", 0, ["s_in", "n_out"], "", '<stop lane="s_in_0" endPos="185" duration="2000"/>')
    net, dirs, routes = scenario(tmp_path, "parked", extra=[parked])
    r = check_service(net, dirs, routes)
    row = turn(r, SN)
    assert row["status"] == "FAIL", r["lines"]
    assert row["verdict"] == "SERVICE LOSS" and row["floor"][0] >= 3 and max(row["cars"]) <= 1
    assert turn(r, WE)["status"] == "PASS" and r["status"] == "FAIL"


def test_newly_blocked_exit_asks_for_inspection(tmp_path):
    control = scenario(tmp_path, "ok")
    parked = ("parked", 0, ["e_out"], 'departPos="5"', '<stop lane="e_out_0" endPos="6" duration="2000"/>')
    net, dirs, routes = scenario(tmp_path, "blocked", extra=[parked])
    r = check_service(net, dirs, routes, control_dirs=control[1], control_net=control[0], control_routes=control[2])
    row = turn(r, WE)
    assert row["status"] == "INSPECT", r["lines"]
    assert row["verdict"] == "INCONCLUSIVE exit blocked" and min(row["exit_blocked"]) > .5
    assert "e_in -> w_out" in row["signal_group"]
    assert r["status"] == "INCONCLUSIVE"                                  # never a pass


def test_a_light_that_was_not_recorded_gives_no_answer(tmp_path):
    """A missing record must never be read as "red"."""
    net, dirs, routes = scenario(tmp_path, "ok")
    path = tmp_path / "ok" / "s42" / "tls_states.xml"
    path.write_text(path.read_text().replace('id="C"', 'id="other"'))
    r = check_service(net, dirs, routes)
    assert r["status"] == "INCONCLUSIVE" and "no state" in r["lines"][0]


# ---------------- counting cars where two junctions are close together --------------------------------

def test_a_car_already_inside_the_next_junction_is_counted(tmp_path):
    """in -> junction A -> 14 m road -> junction B: one second later the car can be inside B."""
    nodes = dict(w=(0, 0), A=(100, 0), B=(125, 0), e=(250, 0), s=(100, -80), t=(125, -80))
    net = Net(build(tmp_path, nodes, [("in", "w", "A", 1), ("short", "A", "B", 1), ("out", "B", "e", 1),
                                      ("sa", "s", "A", 1), ("sb", "t", "B", 1)]))
    turns = service.turns_of(net, ["A"])
    inside_b = service.turns_of(net, ["B"])[("short", "out")][0]["chain"][0]
    assert net.lanes["short_0"]["length"] < service.ONE_SECOND

    def counted(lane):
        frames = [(0.0, {"car": dict(lane="in_0", pos=net.lanes["in_0"]["length"] - 1, speed=0.0)}),
                  (1.0, {"car": dict(lane=lane, pos=1.0, speed=13.9)})]
        return service.measure(net, frames, {}, {"car": ["in", "short", "out"]}, turns)[0][("in", "short")]["through"]

    assert counted("short_0") == 1 and counted(inside_b) == 1 and counted("in_0") == 0
    net.lanes["short_0"]["length"] = 300.0             # too far for one second: it was lifted there (teleport)
    assert counted(inside_b) == 0
