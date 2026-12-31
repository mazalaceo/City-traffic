"""The single rules, checked one at a time (no or very little simulation)."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

import learn_maps as tiny                      # also puts city/micro/learn on the path
import learning
import paths
import reroute
import simulate
from roadgraph import RoadGraph


@pytest.fixture(scope="module")
def two(tmp_path_factory):
    d = tmp_path_factory.mktemp("two")
    net = tiny.build(d, "two", tiny.ENDS + tiny.SHORT + tiny.LONG, lights={"m": (20, 40)})
    return RoadGraph(net)


def numbers(graph, text):
    return [graph.index[e] for e in text.split()]


def test_settings_are_checked():
    with pytest.raises(ValueError, match="unknown"):
        learning.load_config(dict(net="a", trips="b", learn_wieght=1))
    with pytest.raises(NotImplementedError):
        learning.load_config(dict(net="a", trips="b", departure_time_choice=True))
    with pytest.raises(ValueError):
        learning.load_config(dict(net="a", trips="b", choice_rule="coin"))


def test_fewer_drivers_reconsider_as_days_pass():
    cfg = learning.DEFAULTS
    shares = [learning.reconsider_share(day, cfg) for day in range(1, 40)]
    assert shares[0] == cfg["reconsider_first"]
    assert all(a >= b for a, b in zip(shares, shares[1:]))
    assert shares[-1] == cfg["reconsider_min"]


def test_memory_is_capped_and_keeps_the_current_route():
    known = [np.array([1]), np.array([2]), np.array([3])]
    slowness = {1: 99, 2: 10, 3: 50, 4: 20}
    felt = lambda routes: np.array([slowness[r[0]] for r in routes], float)
    k = learning.add_route(known, np.array([4]), 3, 0, felt)       # route 1 is slowest but is in use
    assert [r[0] for r in known] == [1, 2, 4] and known[k][0] == 4
    assert learning.add_route(known, np.array([2]), 3, 0, felt) == 1 and len(known) == 3


def test_personal_taste_is_small_and_stays_the_same():
    a = [paths.taste(42, 7, e, 0.05) for e in range(2000)]
    assert a == [paths.taste(42, 7, e, 0.05) for e in range(2000)]
    assert min(a) >= 0.95 and max(a) <= 1.05 and abs(np.mean(a) - 1) < 0.005
    assert a != [paths.taste(42, 8, e, 0.05) for e in range(2000)]


def test_best_route_depends_on_the_time_of_day(two):
    E = np.tile(two.free_time, (2, 1))
    E[1, two.index["s1"]] = 500.0                                   # the short way is jammed later
    T = two.arc_times(E)
    router = paths.Router(two, 0, 600, 30, 1)
    routes, plain, _ = router.best(numbers(two, "in in"), numbers(two, "out out"), [0, 1], [0, 900], E, T, 0.0)
    assert [two.ids[e] for e in routes[0]] == ["in", "s1", "s2", "out"]
    assert [two.ids[e] for e in routes[1]] == ["in", "l1", "l2", "out"]
    # the time of a route is the sum of its roads and junction pieces, at the moment each one is reached
    again, _ = router.times(routes, [0, 1], [0, 900], E, T, 0.0)
    assert np.allclose(again, plain)


def test_no_way_gives_an_empty_route_and_no_trip_is_dropped(two, tmp_path):
    router = paths.Router(two, 0, 600, 30, 1)
    E = two.free_time[None, :]
    routes, _, _ = router.best(numbers(two, "out"), numbers(two, "in"), [0], [0], E, two.arc_times(E), 0.0)
    assert len(routes[0]) == 0
    net = tiny.build(tmp_path, "two", tiny.ENDS + tiny.SHORT)
    trips = tiny.demand(tmp_path, per_hour=36, seconds=200, origin="out", dest="in")
    with pytest.raises(ValueError, match="no way"):
        learning.Learner(learning.load_config(dict(net=net, trips=trips)), tmp_path / "x")


def meandata(rows):
    """A small copy of SUMO's road measurement file: rows = (slice begin, road, numbers)."""
    text = "<meandata>"
    for begin in sorted({r[0] for r in rows}):
        text += f'<interval begin="{begin}" end="{begin + 100}">'
        for b, road, v in rows:
            if b == begin:
                text += f'<edge id="{road}" ' + " ".join(f'{k}="{x}"' for k, x in v.items()) + "/>"
        text += "</interval>"
    return text + "</meandata>"


def test_jammed_and_blocked_roads_never_look_fast(two, tmp_path):
    moving = dict(sampledSeconds=200, speed=5, left=8, arrived=0, waitingTime=0)
    stuck = dict(sampledSeconds=300, speed=4, left=0, arrived=0, waitingTime=250)   # nobody gets through
    still = dict(sampledSeconds=100, speed=0, left=0, arrived=0, waitingTime=100)
    (tmp_path / "e.xml").write_text(meandata(
        [(0, "l1", moving), (0, "s1", stuck), (100, "s1", still), (200, "s1", moving)]))
    t = simulate.read_edge_times(tmp_path / "e.xml", two, 0, 100, 3, 0.1)
    l1, l2, s1 = numbers(two, "l1 l2 s1")
    assert np.isclose(t[0, l1], two.length[l1] / 5)                  # measured
    assert np.isclose(t[1, l1], two.free_time[l1])                   # nobody there: empty-road time
    assert np.allclose(t[:, l2], two.free_time[l2])
    assert np.isclose(t[1, s1], two.length[s1] / 0.1)                # standing cars: very slow
    assert t[0, s1] >= 100 + t[1, s1] > two.length[s1] / 4           # driving on in slice 0 means waiting too


def test_a_turn_back_is_seen_and_banned(tmp_path):
    nodes = {"a": (0, 0), "b": (300, 0), "c": (600, 0)}
    edges = [("x", "a", "b", {}), ("-x", "b", "a", {}), ("y", "b", "c", {}), ("-y", "c", "b", {})]
    g = RoadGraph(tiny.build(tmp_path, "back", edges, nodes=nodes, turnarounds=True))
    x, mx, y, my = numbers(g, "x -x y -y")
    assert g.opposite[x] == {mx} and g.opposite[y] == {my}
    assert g.arc_uturn.sum() > 0
    assert g.turns_back([x, y, my, mx]) and not g.turns_back([x, y])
    banned = reroute.banned_behind(g, [x, y], 1, y, 1000.0)
    assert banned[mx] and banned[my] and not banned[y]
    assert not reroute.banned_behind(g, [x, y], 1, y, 1.0)[mx]        # driven too long ago


def test_a_car_changes_route_at_most_the_allowed_number_of_times(two):
    """A make-believe SUMO where a much better way is on offer at every look."""
    ids = two.ids
    current = {"v0": ["in", "l1", "l2", "out"], "v1": ["in", "l1", "l2", "out"]}
    changes = []
    constants = SimpleNamespace(LAST_STEP_MEAN_SPEED=1, LAST_STEP_VEHICLE_NUMBER=2)
    traci = SimpleNamespace(
        edge=SimpleNamespace(getAllSubscriptionResults=lambda: {"l1": {1: 0.1, 2: 30}}),
        vehicle=SimpleNamespace(
            getIDList=lambda: list(current), getRoadID=lambda v: "in", getRouteIndex=lambda v: 0,
            getRoute=lambda v: current[v], getLanePosition=lambda v: 0.0,
            setRoute=lambda v, route: changes.append((v, route))),             # the plan stays "long way"
        exceptions=SimpleNamespace(TraCIException=Exception))
    cfg = dict(learning.DEFAULTS, reroute_max_per_trip=2)
    router = paths.Router(two, 0, 300, 30, 1)
    belief = np.tile(two.free_time, (5, 1))
    count, events = {}, []
    for t in (100, 200, 300, 400, 500):
        reroute._one_check(traci, constants, t, cfg, two, router, belief, ids, [two.index["out"]] * 2,
                           {"v0"}, {"v0": 0, "v1": 1}, count, events)
    assert [c[0] for c in changes] == ["v0", "v0"]                     # v1 is not allowed to; v0 twice at most
    assert changes[0][1] == ["in", "s1", "s2", "out"] and count == {"v0": 2}
    assert len(events) == 2 and events[0]["saving_s"] > 60


def test_eligible_drivers_are_a_fixed_share():
    a = reroute.eligible_drivers(1000, 0.2, 42)
    assert a.sum() == 200 and (a == reroute.eligible_drivers(1000, 0.2, 42)).all()
    assert reroute.eligible_drivers(1000, 0.0, 42).sum() == 0
