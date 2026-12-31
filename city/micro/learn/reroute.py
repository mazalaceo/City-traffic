"""Limited route changes during a trip.

SUMO's own rerouting device cannot limit how many times one car changes its mind, so we steer the run
ourselves through TraCI (SUMO's remote control). Every `reroute_period_s` seconds we look at the cars that are
allowed to change (a fixed share of drivers), and give a new route only if it saves enough time.

Limits, all enforced here:
  * only drivers in `eligible` (the same people every day),
  * at most `reroute_max_per_trip` changes per trip,
  * the saving must be over max(reroute_min_saving_s, reroute_min_saving_share x remaining time),
  * no turnaround, and no driving back along a street driven in the last `reroute_no_turnback_m` metres.
"""
import contextlib
import os
import time
from pathlib import Path

import numpy as np

from paths import slice_of
from simulate import sumo_binary

MIN_TURN_DISTANCE_M = 50.0      # ASSUMED: closer than this to the junction, the next road can't be changed


def eligible_drivers(n, share, seed):
    """A fixed share of drivers who may change route on the way (the same ones every day)."""
    mask = np.zeros(n, bool)
    mask[np.random.default_rng([seed, 7]).choice(n, int(round(share * n)), replace=False)] = True
    return mask


def banned_behind(graph, route, position, start, within_m, lane_position=None):
    """Roads that would take the car back the way it came: opposites of the roads driven lately."""
    banned = np.zeros(graph.n_road, bool)
    driven = 0.0
    for k in range(position, -1, -1):
        for j in graph.opposite[route[k]]:
            banned[j] = True
        if k == position and lane_position is not None:
            driven += lane_position
        else:
            driven += graph.length[route[k]]
        if driven > within_m:
            break
    banned[start] = False
    return banned


def run_with_reroute(cmd, day_dir, cfg, graph, router, belief, ids, dest_of, eligible_ids, driver_number, end):
    """Run one morning step by step. Returns (seconds of computing, list of route changes)."""
    import traci
    import traci.constants as tc

    os.environ["SUMO_HOME"] = str(Path(sumo_binary()).parent.parent)
    start_clock = time.time()
    events, count = [], {}
    with open(Path(day_dir) / "console.txt", "w") as out:
        saved = os.dup(2)                        # send SUMO's messages to console.txt, not the screen
        os.dup2(out.fileno(), 2)
        try:
            with contextlib.redirect_stdout(out):
                traci.start(cmd, stdout=out)
        finally:
            os.dup2(saved, 2)
            os.close(saved)
        try:
            for i in range(graph.n_road):        # ask SUMO to report speed and car count of every road
                traci.edge.subscribe(ids[i], [tc.LAST_STEP_MEAN_SPEED, tc.LAST_STEP_VEHICLE_NUMBER])
            t = float(router.begin)
            while t < end:
                t = min(end, t + cfg["reroute_period_s"])
                traci.simulationStep(t)
                if t >= end:
                    break
                _one_check(traci, tc, t, cfg, graph, router, belief, ids, dest_of, eligible_ids, driver_number,
                           count, events)
        finally:
            traci.close()
    return time.time() - start_clock, events


def _one_check(traci, tc, t, cfg, graph, router, belief, ids, dest_of, eligible_ids, driver_number, count, events):
    """Look at every allowed car on the road now and offer it a better route."""
    cars = [v for v in traci.vehicle.getIDList() if v in eligible_ids and count.get(v, 0) < cfg["reroute_max_per_trip"]]
    if not cars:
        return
    # road times as a driver would see them now: live speeds for this and the next slice, habit for later
    live = belief.copy()
    now = slice_of(t, router.begin, router.slice_s, len(belief))
    speeds = traci.edge.getAllSubscriptionResults()
    for i in range(graph.n_road):
        r = speeds.get(ids[i])
        if r is None:
            continue
        if r[tc.LAST_STEP_VEHICLE_NUMBER] > 0:
            seconds = graph.length[i] / max(r[tc.LAST_STEP_MEAN_SPEED], cfg["min_speed_ms"])
        else:
            seconds = graph.free_time[i]
        live[now:now + 2, i] = seconds
    arcs = graph.arc_times(live)

    for v in cars:
        road = traci.vehicle.getRoadID(v)
        if road not in graph.index or road.startswith(":"):
            continue                                       # inside a junction or being teleported
        position = traci.vehicle.getRouteIndex(v)
        names = traci.vehicle.getRoute(v)
        route = [graph.index[e] for e in names]
        if position < 0 or position >= len(route) - 1 or names[position] != road:
            continue
        here = position
        lane_position = traci.vehicle.getLanePosition(v)
        lane_left = graph.length[route[position]] - lane_position
        if lane_left < MIN_TURN_DISTANCE_M:
            here = position + 1                            # too late for this junction: decide from the next road
        if here >= len(route) - 1:
            continue
        rest = np.array(route[here:], np.int64)
        d = driver_number[v]
        when = t if here == position else t + lane_left / 10.0   # ASSUMED 10 m/s to the junction
        plain, felt = router.times([rest], [d], [when], live, arcs, cfg["taste_spread"])
        banned = banned_behind(graph, route, position, route[here], cfg["reroute_no_turnback_m"], lane_position)
        new, new_plain, new_felt = router.best([route[here]], [dest_of[d]], [d], [when], live, arcs, cfg["taste_spread"],
                                       banned=banned, ban_uturn=True)
        new = new[0]
        if len(new) == 0 or np.array_equal(new, rest):
            continue
        saving = felt[0] - new_felt[0]
        if saving <= max(cfg["reroute_min_saving_s"], cfg["reroute_min_saving_share"] * felt[0]):
            continue
        full = [ids[e] for e in route[position:here]] + [ids[e] for e in new]
        try:
            traci.vehicle.setRoute(v, full)
        except traci.exceptions.TraCIException:
            continue                                       # SUMO refused (no lane leads there): keep the route
        count[v] = count.get(v, 0) + 1
        events.append(dict(t=t, vehicle=v, road=road, number=count[v],
                           saving_s=round(float(plain[0] - new_plain[0]), 1),
                           felt_saving_s=round(float(saving), 1),
                           old=[ids[e] for e in route[position:]], new=full))
