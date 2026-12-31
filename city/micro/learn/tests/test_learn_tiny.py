"""Whole daily loops on tiny maps where we know what should happen. Uses SUMO; about half a minute."""
import json

import numpy as np
import pytest

import learn_maps as tiny
import learning
import run
import simulate

TWO = tiny.ENDS + tiny.SHORT + tiny.LONG
LIGHT = {"m": (20, 40)}
A, B = "in s1 s2 out", "in l1 l2 out"
TIMING = ("sumo_s", "total_s")


@pytest.fixture(scope="module")
def two(tmp_path_factory):
    d = tmp_path_factory.mktemp("two")
    return d, tiny.build(d, "two", TWO, lights=LIGHT), tiny.demand(d)     # 900 cars an hour for 15 minutes


def accounting_holds(learner):
    for s in learner.summaries:
        assert s["finished"] + s["unfinished_on_road"] + s["never_entered"] == s["scheduled"] == learner.n


def test_learned_split_matches_a_brute_force_scan(two):
    """Try many fixed splits in the same simulator; learning must land near the one where both ways are equal."""
    d, net, trips = two
    n = 225
    late = np.arange(n) >= 75                   # skip the first 5 minutes while the queue forms
    learner = tiny.learn(d, "split", net, trips, 15)
    accounting_holds(learner)

    splits = [0.5, 0.55, 0.6, 0.65, 0.7, 0.75]
    difference = []
    for p in splits:
        values = []
        for seed in (1, 2, 3):
            on_a = np.zeros(n, bool)
            on_a[np.random.default_rng(seed).choice(n, int(round(p * n)), replace=False)] = True
            t = np.array(tiny.run_fixed(d, net, trips, [A if x else B for x in on_a], seed=seed))
            values.append(t[late & on_a].mean() - t[late & ~on_a].mean())
        difference.append(np.mean(values))
    assert difference[0] < 0 < difference[-1]
    k = next(i for i, v in enumerate(difference) if v > 0)
    equal_split = np.interp(0, difference[k - 1:k + 1], splits[k - 1:k + 1])

    on_short = np.array(tiny.uses(learner, "s1"))
    learned = on_short[late].mean()
    print(f"equal-times split {equal_split:.3f}, learned {learned:.3f}")
    assert abs(learned - equal_split) <= 0.10                            # stated tolerance
    means = np.zeros(2)
    for seed in (1, 2, 3):
        t = np.array(tiny.run_fixed(d, net, trips, [A if x else B for x in on_short], seed=seed))
        means += [t[late & on_short].mean(), t[late & ~on_short].mean()]
    assert abs(means[0] - means[1]) / means.mean() <= 0.15               # both ways take about as long
    assert learner.summaries[-1]["gap"] < learner.summaries[0]["gap"] / 3
    assert abs(learner.summaries[-1]["estimate_over_experienced"] - 1) < 0.1
    for s in learner.summaries:                  # "how many" and "by how much" agree with each other
        assert (s["can_save_median_s"] > learner.cfg["min_saving_s"]) == (s["can_save_share"] > 0)
        assert (s["can_save_minutes_share"] > 0) == (s["can_save_share"] > 0)


def test_new_road_is_found_and_one_day_memory_does_not_flip_flop(two, tmp_path):
    d, net, trips = two
    old = tiny.build(tmp_path, "old", tiny.ENDS + tiny.LONG)
    tiny.learn(tmp_path, "base", old, trips, 3)

    def history(name, **settings):
        learner = tiny.learn(tmp_path, name, net, trips, 0, warm_start=tmp_path / "base", **settings)
        assert tiny.share(learner, "s1") == 0                            # on day 1 nobody knows the road
        shares = []
        for _ in range(12):
            learner.run_day()
            shares.append(tiny.share(learner, "s1"))
        accounting_holds(learner)
        return np.array(shares)

    damped = history("damped", learn_weight=1.0)                         # memory of one day only
    assert damped[0] > 0.3 and abs(damped[-4:].mean() - 0.65) < 0.15
    assert np.abs(np.diff(damped[-6:])).max() < 0.05
    wild = history("wild", learn_weight=1.0, reconsider_first=100, reconsider_min=1.0)
    assert np.abs(np.diff(wild[-6:])).max() > 0.2                        # without damping it does flip-flop


def test_closed_road_is_forgotten_and_nobody_is_lost(two, tmp_path):
    d, net, trips = two
    tiny.learn(tmp_path, "open", net, trips, 4)
    closed = tiny.build(tmp_path, "closed", tiny.ENDS + tiny.LONG)
    learner = tiny.learn(tmp_path, "shut", closed, trips, 3, warm_start=tmp_path / "open")
    accounting_holds(learner)
    assert learner.summaries[-1]["finished"] == learner.n
    assert all(len(known) == 1 for known in learner.routes)


def test_blocked_road_never_looks_attractive(tmp_path):
    """The short way has a light that never turns green, and cars are never lifted over it."""
    net = tiny.build(tmp_path, "red", TWO, lights={"m": (0, 60)})
    trips = tiny.demand(tmp_path, per_hour=600, seconds=600)
    learner = tiny.learn(tmp_path, "red", net, trips, 5, time_to_teleport_s=-1)
    accounting_holds(learner)
    first = learner.summaries[0]
    assert first["finished"] == 0 and first["never_entered"] > 0 and first["mean_trip_is_lower_bound"]
    assert first["mean_trip_min"] > 10                                   # unfinished cars count their time
    g = learner.graph
    assert learner.belief[:, g.index["s1"]].min() > 20 * g.free_time[g.index["s1"]]
    # everyone who has thought again at least once has left the blocked road
    never = np.ones(learner.n, bool)
    for day in range(1, 6):
        share = learning.reconsider_share(day, learner.cfg)
        never &= np.random.default_rng([learner.cfg["seed"], 2, day]).random(learner.n) >= share
    assert (np.array(tiny.uses(learner, "s1")) == never).all()


def test_stopping_and_continuing_gives_the_same_result(two, tmp_path):
    d, net, trips = two
    settings = dict(reroute_share=0.2, reroute_period_s=30, reroute_min_saving_s=10)
    whole = tiny.learn(tmp_path, "whole", net, trips, 4, **settings)
    tiny.learn(tmp_path, "parts", net, trips, 2, **settings)
    parts = tiny.learn(tmp_path, "parts", net, trips, 4, **settings)
    strip = lambda lines: [{k: v for k, v in s.items() if k not in TIMING} for s in lines]
    assert strip(tiny.day_lines(tmp_path / "whole")) == strip(tiny.day_lines(tmp_path / "parts"))
    assert np.array_equal(whole.belief, parts.belief) and np.array_equal(whole.chosen, parts.chosen)
    assert sorted(p.name for p in (tmp_path / "whole").glob("day_*")) == ["day_004"]     # old days deleted
    # in-trip changes: only the allowed drivers, once each
    events = [json.loads(x) for x in (tmp_path / "whole" / "day_004" / "reroutes.jsonl").read_text().splitlines()]
    allowed = {whole.ids[i] for i in np.flatnonzero(whole.eligible)}
    assert len(allowed) == round(0.2 * whole.n)
    assert events and {e["vehicle"] for e in events} <= allowed
    assert len({e["vehicle"] for e in events}) == len(events)
    assert whole.summaries[0]["reroutes"] > 0
    # the road SUMO says was driven is the new one
    driven = simulate.read_vehroutes(tmp_path / "whole" / "day_004" / "vehroute.xml", whole.graph.index)
    for e in events:
        assert [whole.graph.ids[r] for r in driven[e["vehicle"]][0]] == e["new"]


def test_command_line_continues_and_refuses_changed_settings(two, tmp_path, capsys):
    d, net, trips = two
    settings = dict(net=net, trips=trips, days=1, end_s=1500, slice_s=120, initial_routes="file")
    # a demand file with routes: everyone's habit is the long way
    routed = tmp_path / "routes.rou.xml"
    routed.write_text("<routes>" + "".join(f'<vehicle id="v{i}" depart="{4 * i}"><route edges="{B}"/></vehicle>'
                                           for i in range(50)) + "</routes>")
    (tmp_path / "cfg.json").write_text(json.dumps(dict(settings, trips=str(routed))))
    cfg, out = str(tmp_path / "cfg.json"), str(tmp_path / "out")
    run.main([cfg, "--out", out])
    output = capsys.readouterr().out
    assert "Stop rule not met on day 1" in output and "converged" not in output
    assert tiny.day_lines(out)[0]["finished"] == 50
    run.main([cfg, "--out", out, "--days", "2"])
    assert [s["day"] for s in tiny.day_lines(out)] == [1, 2]
    run.main(["--report", out, out])
    output = capsys.readouterr().out
    assert "Trip min" in output and "min..max" in output and "42,42" in output
    assert str(tiny.day_lines(out)[-1]["mean_trip_min"]) in output and "converged" not in output
    (tmp_path / "cfg.json").write_text(json.dumps(dict(settings, trips=str(routed), learn_weight=0.9)))
    with pytest.raises(SystemExit, match="other settings"):
        run.main([cfg, "--out", out])


def test_a_changed_map_is_not_continued(tmp_path):
    """Same road names, other speeds: the old travel-time memory must not be reused by accident."""
    net, trips = tiny.build(tmp_path, "two", TWO, lights=LIGHT), tiny.demand(tmp_path, seconds=60)
    tiny.learn(tmp_path, "run", net, trips, 1)
    slower = [(name, a, b, dict(extra, speed=8)) for name, a, b, extra in TWO]
    assert tiny.build(tmp_path, "two", slower, lights=LIGHT) == net          # rebuilt under the same name
    with pytest.raises(ValueError, match="another map file"):
        tiny.learn(tmp_path, "run", net, trips, 2)


def test_braess_shortcut(tmp_path):
    """Braess' puzzle: does an extra link make everyone's trip longer? Reported, not forced."""
    nodes = {"a": (0, 0), "o": (200, 0), "p": (450, 150), "A": (600, 200), "B": (600, -200),
             "q": (750, -150), "z": (1000, 0), "e": (1200, 0)}
    edges = [("in", "a", "o", {}), ("oA1", "o", "p", {}), ("oA2", "p", "A", {}), ("Az", "A", "z", {"length": 900}),
             ("oB", "o", "B", {"length": 900}), ("Bz1", "B", "q", {}), ("Bz2", "q", "z", {}), ("out", "z", "e", {})]
    lights = {"p": (20, 40), "q": (20, 40)}
    trips = tiny.demand(tmp_path)
    early, late = {}, {}
    for name, extra in (("without", []), ("with", [("AB", "A", "B", {"length": 30})])):
        net = tiny.build(tmp_path, name, edges + extra, nodes=nodes, lights=lights)
        learner = tiny.learn(tmp_path, name, net, trips, 40)
        accounting_holds(learner)
        minutes = [s["mean_trip_min"] for s in learner.summaries]
        early[name], late[name] = np.mean(minutes[5:10]), np.mean(minutes[-5:])
        assert learner.summaries[-1]["gap"] < 0.1
    print(f"Braess, mean trip without / with the link: days 6-10 {early['without']:.2f} / {early['with']:.2f} min, "
          f"days 36-40 {late['without']:.2f} / {late['with']:.2f} min")
    assert early["with"] > 1.3 * early["without"]                         # learning takes many days here
    assert tiny.share(learner, "AB") > 0                                  # the link is used
