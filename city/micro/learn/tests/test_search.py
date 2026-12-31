"""ASSUMED random roads. SOFTWARE TEST against every simple route."""
from types import SimpleNamespace

import numpy as np
import pytest

import learn_maps
import paths


def small_map(rng):
    n = int(rng.integers(4, 10))
    # Keep a way through. Extra turns can lead backwards or into dead ends.
    turns = rng.random((n, n)) < .28
    np.fill_diagonal(turns, False)
    turns[np.arange(n - 1), np.arange(1, n)] = True
    tail, head = np.where(turns)
    graph = SimpleNamespace(n_road=n, out_start=np.searchsorted(tail, np.arange(n + 1)),
                            arc_to=head, arc_uturn=rng.random(len(head)) < .1,
                            start_xy=np.zeros((n, 2)), end_xy=np.zeros((n, 2)), vmax=10.)
    roads = rng.integers(1, 19, (5, n)).astype(float)
    junctions = rng.integers(0, 8, (5, len(head))).astype(float)
    return graph, roads, junctions


def list_all(g, roads, junctions, start, spread):
    """Hand clock. Visit roads once each. No pruning by time, cost or slice."""
    answers = {}

    def visit(route, clock, felt):
        i = route[-1]
        duration = roads[min(4, int(clock // 10)), i]
        clock += duration
        felt += duration * paths.taste(7, 0, i, spread)
        if i == g.n_road - 1:
            answers[route] = clock - start, felt
            return
        for a in range(g.out_start[i], g.out_start[i + 1]):
            j = g.arc_to[a]
            if j not in route:
                turn = junctions[min(4, int(clock // 10)), a]
                visit(route + (j,), clock + turn, felt + turn + 30 * g.arc_uturn[a])

    visit((0,), start, 0.)
    return answers


@pytest.mark.parametrize("spread", [0., .05])
def test_random_search(spread):
    rng = np.random.default_rng(572)
    maps = [(small_map(rng), float(rng.integers(10))) for _ in range(1200)]
    errors = []
    count = 0
    for (g, roads, turns), start in maps:
        if not spread:
            g.arc_uturn[:] = False
        else:
            g.arc_uturn[:] = rng.random(len(g.arc_to)) < .1
        router = paths.Router(g, 0, 10, 30, 7)
        answers = list_all(g, roads, turns, start, spread)
        count += len(answers)
        best = min(f for _, f in answers.values())
        route, plain, felt = router.best([0], [g.n_road - 1], [0], [start], roads, turns, spread)
        p, f = answers[tuple(route[0])]
        assert abs(p - plain[0]) < 1e-8 and abs(f - felt[0]) < 1e-8
        assert felt[0] >= best - 1e-8
        if felt[0] > best + 1e-8:
            errors.append(felt[0] - best)
    print("spread", spread, "routes", count, "misses", len(errors), "/", len(maps),
          "sum, mean miss, max (s)", round(sum(errors), 4),
          round(sum(errors) / max(len(errors), 1), 4), round(max(errors, default=0), 4))
    assert not errors


def test_city_check_includes_last_road(monkeypatch):
    # Pad a diamond with isolated roads to exercise the city-sized search.
    n = 1000
    graph = SimpleNamespace(n_road=n, out_start=np.array([0, 2, 3, 4] + [4] * (n - 3)),
                            arc_to=np.array([1, 2, 3, 3]), arc_uturn=np.zeros(4, bool),
                            start_xy=np.zeros((n, 2)), end_xy=np.zeros((n, 2)), vmax=10.)
    roads = np.ones((2, n))
    roads[:, 1:3] = [8, 9]
    roads[0, 3] = 100
    turns = np.zeros((2, 4))
    router = paths.Router(graph, 0, 10, 0, 7)
    query = (np.array([0]), np.array([3]), np.array([0]), np.array([0.]), roads, turns)
    _, fast, _ = router.best(*query, 0.)
    assert fast[0] == 109
    check = router.check_sample(*query, fast)
    assert check["checked"] == check["misses"] == 1
    assert check["mean_s"] == check["max_s"] == 98
    assert check["unresolved"] == 0
    monkeypatch.setattr(paths, "CHECK_STEPS", 1)
    unknown = router.check_sample(*query, fast)
    assert unknown["unresolved"] == 1 and unknown["checked"] == 0
    assert unknown["mean_s"] is None and unknown["max_s"] is None


def test_fast_error_against_every_route(monkeypatch):
    # Exercise the same backwards bound and forward search used in city reports.
    monkeypatch.setattr(paths, "EXACT_ROADS", 0)
    rng = np.random.default_rng(572)
    misses = 0
    for _ in range(1200):
        g, roads, turns = small_map(rng)
        g.arc_uturn[:] = False
        start = float(rng.integers(10))
        answers = list_all(g, roads, turns, start, 0.)
        router = paths.Router(g, 0, 10, 0, 7)
        query = ([0], [g.n_road - 1], [0], [start], roads, turns)
        _, fast, _ = router.candidate(*query, 0.)
        check = router.check_sample(*query, fast)
        error = fast[0] - min(t for t, _ in answers.values())
        assert check["unresolved"] == 0
        assert check["mean_s"] == check["max_s"] == error
        misses += check["misses"]
    assert misses == 81


def test_same_slice_before_the_drop():
    # Both choices reach road 3 in slice zero. They leave it in different slices.
    g = SimpleNamespace(n_road=5, out_start=np.array([0, 2, 3, 4, 5, 5]),
                        arc_to=np.array([1, 2, 3, 3, 4]), arc_uturn=np.zeros(5, bool),
                        start_xy=np.zeros((5, 2)), end_xy=np.zeros((5, 2)), vmax=10.)
    roads = np.array([[1., 7, 8, 1, 100], [1., 7, 8, 1, 1]])
    turns = np.zeros((2, 5))
    router = paths.Router(g, 0, 10, 0, 7)
    routes, times, _ = router.best([0], [4], [0], [0], roads, turns, 0.)
    assert routes[0].tolist() == [0, 2, 3, 4] and times[0] == 11
    banned = np.array([False, False, True, False, False])
    routes, times, _ = router.best([0], [4], [0], [0], roads, turns, 0., banned)
    assert routes[0].tolist() == [0, 1, 3, 4] and times[0] == 109
