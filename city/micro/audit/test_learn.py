"""SOFTWARE TEST with ASSUMED roads. The simulation lasts two seconds."""
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import accounting
import runfiles
import learning
import paths
import reroute
import simulate


@pytest.fixture(scope="module")
def morning(tmp_path_factory):
    folder = tmp_path_factory.mktemp("morning")
    nodes, edges, net, demand = [folder / (s + ".xml") for s in ("nodes", "edges", "net", "trips")]
    nodes.write_text('<nodes><node id="a" x="0" y="0"/><node id="b" x="500" y="0"/></nodes>')
    edges.write_text('<edges><edge id="r" from="a" to="b" numLanes="1" speed="10"/></edges>')
    converter = Path(simulate.sumo_binary()).with_name("netconvert")
    subprocess.run([converter, "-n", nodes, "-e", edges, "-o", net], check=True, timeout=10)
    demand.write_text('<routes>' + ''.join(
        f'<trip id="{i}" from="r" to="r" depart="0"/>' for i in range(3)) + '</routes>')
    cfg = learning.load_config(dict(net=net, trips=demand, end_s=2, slice_s=1, time_to_teleport_s=-1))
    learner = learning.Learner(cfg, folder / "run")
    return learner, learner.run_day()


def test_counts(morning):
    learner, s = morning
    assert (s["scheduled"], s["finished"], s["unfinished_on_road"], s["never_entered"]) == (3, 0, 1, 2)
    assert s["mean_trip_is_lower_bound"] and s["mean_drive_min"] == 0.033
    assert s["sim_seed"] == 42001 and not s["converged"]
    assert s["gap"] == s["gap_today"] == s["switched_share"] == 0
    assert s["estimate_over_experienced"] is None
    assert learner.belief[0, 0] != learner.belief[1, 0]
    print(simulate.read_tripinfo(learner.out / "day_001" / "tripinfo.xml"))
    print(s["mean_trip_min"], s["mean_wait_outside_min"])


def test_means(morning):
    _, s = morning
    assert s["mean_trip_min"] == round(6 / 3 / 60, 3)
    assert s["mean_wait_outside_min"] == round(4 / 3 / 60, 3)


def test_slices_and_lifts(tmp_path):
    assert [paths.slice_of(t, 10, 30, 2) for t in (0, 10, 39.9, 40, 70)] == [0, 0, 0, 1, 1]
    graph = SimpleNamespace(free_time=np.array([2.0]), index={"a": 0}, length=[20])
    xml = tmp_path / "edges"
    xml.write_text('<data><interval begin="10" end="40"><edge id="a" speed="1" sampledSeconds="60" '
                   'waitingTime="40" left="0"/></interval><interval begin="40" end="70">'
                   '<edge id="a" speed="5" sampledSeconds="10" left="2"/></interval></data>')
    assert simulate.read_edge_times(xml, graph, 10, 30, 2, .1).tolist() == [[34], [4]]
    log = tmp_path / "log"
    log.write_text("Teleporting vehicle 'v'; waited too long\n" * 2)
    assert simulate.count_teleports(log) == 2  # events here


def diamond(limit=5):
    # 0 -> (1 or 2) -> 3. Zero heuristic distance isolates the clock.
    graph = SimpleNamespace(n_road=4, out_start=np.array([0, 2, 3, 4, 4]),
                            arc_to=np.array([1, 2, 3, 3]), arc_uturn=np.zeros(4, bool),
                            start_xy=np.zeros((4, 2)), end_xy=np.zeros((4, 2)), vmax=10.,
                            turns_back=lambda r: False)
    learner = learning.Learner.__new__(learning.Learner)
    learner.cfg = dict(learning.DEFAULTS, taste_spread=0, reconsider_first=1, route_set_max=limit)
    learner.n, learner.graph = 1, graph
    learner.router = paths.Router(graph, 0, 10, 30, 7)
    learner.origin, learner.dest = np.array([0]), np.array([3])
    learner.routes, learner.chosen = [[np.array([0, 2, 3])]], np.array([0])
    learner.sample = np.array([0])
    learner.belief = np.array([[1., 8, 9, 100], [1., 8, 9, 1]])
    return learner


def test_best_at_boundary():
    obj = diamond()
    # Arrive at road 3 at 9, pay 100. Arrive at 10, pay 1.
    _, times, _ = obj.router.best([0], [3], [0], [0], obj.belief, np.zeros((2, 4)), 0)
    both, _ = obj.router.times([[0, 1, 3], [0, 2, 3]], [0, 0], [0, 0], obj.belief, np.zeros((2, 4)), 0)
    assert list(both) == [109, 11]
    assert times[0] == 11
    obj.belief[:, 3] = 1
    _, times, _ = obj.router.best([0], [3], [0], [0], obj.belief, np.zeros((2, 4)), 0)
    assert times[0] == 10


def test_one_slot():
    obj = diamond(limit=1)
    obj.belief[:, 3] = 1
    switched, _, _ = obj.choose(1, obj.chosen, np.array([0.]), np.array([11.]), np.zeros((2, 4)))
    assert switched == 0
    assert [list(r) for r in obj.routes[0]] == [[0, 2, 3]]
    switched, _, _ = obj.choose(1, obj.chosen, np.array([0.]), np.array([20.]), np.zeros((2, 4)))
    assert switched == 0  # exactly ten seconds
    switched, _, _ = obj.choose(1, obj.chosen, np.array([0.]), np.array([21.]), np.zeros((2, 4)))
    assert switched == 1
    assert [list(r) for r in obj.routes[0]] == [[0, 1, 3]]


@pytest.mark.parametrize("penalty_arc", [1, 0, None])
def test_penalty_minutes(penalty_arc):
    obj = diamond()
    obj.belief[:, 3] = 1
    if penalty_arc is not None:
        obj.graph.arc_uturn[penalty_arc] = True
    arcs = np.zeros((2, 4))
    q = obj.quality(obj.chosen, np.array([0.]), np.array([11.]), np.array([True]), arcs, obj.belief, arcs)
    assert q["gap"] == q["gap_today"] == round(1 / 11, 5)
    assert q["can_save_share"] == q["can_save_minutes_share"] == q["can_save_median_s"] == 0
    assert obj.details["mean_current_felt_s"] == (41 if penalty_arc == 1 else 11)
    assert obj.details["mean_current_drive_s"] == 11
    assert obj.details["mean_drive_saving_s"] == 1
    assert obj.details["mean_felt_saving_s"] == {0: -29, 1: 31, None: 1}[penalty_arc]


def test_warm_clock(morning, tmp_path):
    obj, _ = morning
    # Two 1 s intervals become four 0.5 s intervals. Both early rows belong to second zero.
    other = learning.Learner(dict(obj.cfg, slice_s=0.5), tmp_path, warm_start=obj.out)
    assert np.array_equal(other.belief, obj.belief.repeat(2, axis=0))
    same = learning.Learner(obj.cfg, tmp_path / "same", warm_start=obj.out)
    assert np.array_equal(same.belief, obj.belief)


def test_reroute_draw():
    mask = reroute.eligible_drivers(10, .3, 7)
    assert mask.sum() == 3
    assert np.array_equal(mask, reroute.eligible_drivers(10, .3, 7))


@pytest.mark.parametrize("position", [100, 1000, 1001])
@pytest.mark.parametrize("look_ahead", [False, True])
def test_recent_street(position, look_ahead):
    # The previous street stays protected through 1000 m, even when deciding from road 5.
    # From road 1 or 5 we can take road 2 back or continue on slow road 3.
    if look_ahead:
        old, new = "01534", "1524"
        lengths = [100, position + 20, 100, 100, 100, 1200]
        starts, heads = [0, 1, 2, 3, 4, 4, 6], [1, 5, 4, 4, 2, 3]
    else:
        old, new = "0134", "124"
        lengths = [100, 1200, 100, 100, 100]
        starts, heads = [0, 1, 3, 4, 5, 5], [1, 2, 3, 4, 4]
    n = len(lengths)
    times = [10., 120, 10, 200, 10, 120][:n]
    graph = SimpleNamespace(n_road=n, index={str(i): i for i in range(n)},
                            opposite=[{2}, set(), {0}, set(), set(), set()][:n], length=lengths,
                            out_start=np.array(starts), arc_to=np.array(heads),
                            arc_uturn=np.zeros(n, bool), start_xy=np.zeros((n, 2)), end_xy=np.zeros((n, 2)),
                            vmax=10., arc_times=lambda live: np.zeros((1, n)))
    vehicle = SimpleNamespace(getIDList=lambda: ["v"], getRoadID=lambda v: "1",
                              getRouteIndex=lambda v: 1, getRoute=lambda v: list(old),
                              getLanePosition=lambda v: position, setRoute=lambda v, route: None)
    live = SimpleNamespace(vehicle=vehicle, edge=SimpleNamespace(getAllSubscriptionResults=dict))
    events = []
    reroute._one_check(live, None, 300, dict(learning.DEFAULTS, taste_spread=0), graph,
                       paths.Router(graph, 0, 300, 30, 7), np.array([times]),
                       list(graph.index), [4], {"v"}, {"v": 0}, {}, events)
    if events:
        assert events[0]["new"] == list(new)
        assert events[0]["felt_saving_s"] == 190
    assert [e["saving_s"] for e in events] == ([] if position <= 1000 else [190])


@pytest.mark.parametrize("attr,allowed", [("allow", True), ("disallow", False)])
def test_all_classes(attr, allowed):
    import roadgraph
    assert roadgraph.cars_may_use({attr: "all"}) == allowed
    assert roadgraph.cars_may_use({attr: "passenger"}) == allowed
    assert roadgraph.cars_may_use({attr: "bus"}) != allowed


def test_finished_and_rerouted(tmp_path):
    path = tmp_path / "trips"
    path.write_text('<trips><tripinfo id="v" depart="5" departDelay="3" arrival="25" duration="20"/></trips>')
    assert simulate.read_tripinfo(path)["v"] == (5, 3, 20, True)
    path.write_text('<routes><vehicle id="v"><routeDistribution><route edges="a b"/>'
                    '<route edges="a c" exitTimes="10 -1"/></routeDistribution></vehicle></routes>')
    route, passed = simulate.read_vehroutes(path, dict(a=0, b=1, c=2))["v"]
    assert (list(route), passed) == ([0, 2], 1)


def synthetic_day(tmp_path, monkeypatch, records, slow=0):
    """Feed known trip records through the real daily summary and stop rule."""
    net, demand = tmp_path / "net.xml", tmp_path / "demand.xml"
    # Free times a-b-d = 10 seconds and a-c-d = 30.
    edges = "".join(f'<edge id="{e}"><lane index="0" speed="10" length="{length}" '
                    'shape="0,0 1,0"/></edge>' for e, length in zip("abcd", [10, 80, 280, 10]))
    links = "".join(f'<connection from="{a}" to="{b}" fromLane="0" toLane="0" dir="s"/>'
                    for a, b in ("ab", "ac", "bd", "cd"))
    net.write_text("<net>" + edges + links + "</net>")
    plans, trips = [], []
    for i, (scheduled, entered, delay, duration, arrival) in enumerate(records):
        mid = "c" if i < slow else "b"
        plans.append(f'<vehicle id="{i}" depart="{scheduled}"><route edges="a {mid} d"/></vehicle>')
        trips.append(f'<tripinfo id="{i}" depart="{entered}" departDelay="{delay}" '
                     f'duration="{duration}" arrival="{arrival}"/>')
    demand.write_text("<routes>" + "".join(plans) + "</routes>")

    def supply_results(cmd, folder):
        (folder / "tripinfo.xml").write_text("<trips>" + "".join(trips) + "</trips>")
        (folder / "vehroute.xml").write_text("<routes/>")
        (folder / "edges.xml").write_text("<data/>")
        (folder / "sumo.log").write_text("")
        return 0

    monkeypatch.setattr(simulate, "run_sumo", supply_results)
    cfg = learning.load_config(dict(net=net, trips=demand, initial_routes="file", end_s=60,
                                    taste_spread=0, time_to_teleport_s=-1))
    learner = learning.Learner(cfg, tmp_path / "run")
    learner.day, learner.good_days = 7, 2
    return learner.run_day()


def test_mixed_mean(tmp_path, monkeypatch):
    # Total elapsed 12, 50 and 20. Only two entrants, with 10 and 45 driving.
    s = synthetic_day(tmp_path, monkeypatch, [(0, 2, 2, 10, 12), (10, 15, 5, 45, -1), (40, -1, 20, 0, -1)])
    assert [s[k] for k in ("finished", "unfinished_on_road", "never_entered")] == [1, 1, 1]
    assert s["mean_trip_is_lower_bound"]
    assert s["mean_trip_min"] == round(82 / 180, 3)
    assert s["mean_drive_min"] == round(55 / 120, 3)
    assert s["mean_wait_outside_min"] == 27 / 180
    print("Mixed mean minutes", s["mean_trip_min"], s["mean_drive_min"], s["mean_wait_outside_min"])


@pytest.mark.parametrize("others", [951, 950, 949])
def test_stop_rounding(tmp_path, monkeypatch, others):
    records = [(0, 0, 0, 30, 30)] * 50 + [(0, 0, 0, 10, 10)] * others
    s = synthetic_day(tmp_path, monkeypatch, records, slow=50)
    assert s["day"] == 8 and s["can_save_median_s"] == 20
    assert s["gap"] == round(50 * 20 / (50 * 30 + others * 10), 5)
    assert s["can_save_share"] == round(50 / (50 + others), 4)
    assert s["converged"] == (50 / (50 + others) < 0.05)


def account_morning(morning, folder, write_waiting):
    learner, _ = morning
    demand = learner.out / "day_001" / "routes.rou.xml"
    cmd = simulate.sumo_command(learner.cfg["net"], demand, folder, 0, 2, 1, 42001, -1)
    cmd[cmd.index("--tripinfo-output.write-undeparted") + 1] = str(write_waiting).lower()
    simulate.run_sumo(cmd + ["--summary-output", str(folder / "summary.xml")], folder)
    records = simulate.read_tripinfo(folder / "tripinfo.xml")
    assert sum(r[0] is not None for r in records.values()) == 1
    assert sum(r[0] is None for r in records.values()) == (2 if write_waiting else 0)
    final = runfiles.summary(folder)[-1]
    assert (final["inserted"], final["running"], final["waiting"]) == (1, 1, 2)
    result = accounting.check_accounting(folder, [demand])
    print("Undeparted output", write_waiting, result["status"], result["lines"][3:])
    return result


def test_entrant_records(morning, tmp_path):
    assert account_morning(morning, tmp_path, False)["status"] == "PASS"


def test_waiting_records(morning, tmp_path):
    r = account_morning(morning, tmp_path, True)
    assert r["status"] == "PASS"
    data = r["data"]
    assert (data["entered"], data["driving"], data["waiting_outside"]) == (1, 1, 2)
