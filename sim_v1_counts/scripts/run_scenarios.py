"""
Step 4: run every scenario with every seed (same traffic for all scenarios).

Scenarios (see config.SCENARIOS):
  A_baseline           calibrated 2012 situation: no bus lane, uncoordinated signals
  B_buslane            kerb lane bus-only, fully respected (open to all in the last
                       80 m before a junction so cars can turn right)
  C_buslane_tsp        B + transit signal priority (buses get green extension /
                       early green; see simlib._run_with_tsp)
  D_retiming           no bus lane; green split matched to demand + eastbound green wave
  E_buslane_violation  B, but 20% of car drivers ignore the bus lane (ASSUMPTION)

Signal settings for A, B, C, E are the CALIBRATED ones (calibrated.json), so the
only thing that changes between A and B is the bus lane, etc.

It also reruns A with seed 1 a second time (folder ..._repeat) to check that the
simulation is deterministic (same seed -> identical result).

Writes output/scenarios/<scenario>_seed<N>/ (see simlib.py) and scenario_plans.json.
"""
import json
import os
import shutil
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import config as C          # noqa: E402
import data_inputs as D     # noqa: E402
import simlib               # noqa: E402

OUT = os.path.join(ROOT, "output", "scenarios")
COUNTS = D.hourly_counts()
CAL = json.load(open(os.path.join(ROOT, "calibrated.json")))


def demand_matched_share():
    """Scenario D: split the green in proportion to the busiest lane of each road.

    Uses the expected 08:00-09:00 flows (same formulas as make_demand.py) and the
    saturation flow from the data (SP00083: 2000 vehicles per lane per hour of green).
    Flow ratio y = vehicles per hour in the busiest lane / saturation flow.
    Peace Avenue gets the share y_main / (y_main + y_side) of the shareable green
    (Webster's classic rule). Left-turn pockets have their own fixed phase.
    """
    s = C.SATURATION_FLOW_PCU_H["value"]
    h = C.MEASURED_HOUR["value"]
    t = D.turning_shares(h)
    sh = D.class_shares()
    G = {d: COUNTS[d][h] * (1 - sh[d]["bus"]) for d in ("WE", "EW")}      # general traffic
    bus = {d: COUNTS[d][h] * sh[d]["bus"] for d in ("WE", "EW")}
    p = {d: t[d]["leave_right"] + t[d]["leave_left"] for d in ("WE", "EW")}
    # Peace Avenue: straight on + right turn share the 3 normal lanes
    y_main = max((G[d] * (1 - t[d]["leave_left"]) + bus[d]) / 3 / s for d in ("WE", "EW"))
    # side streets: lane 1 = left turn only, lane 0 = right turn + straight on
    join = {d: G[d] * p[d] for d in ("WE", "EW")}
    cross = (join["WE"] + join["EW"]) * t["cross_ratio"]
    nN, nS = t["WE"]["enter_from_N"], 1 - t["WE"]["enter_from_N"]
    wN, wS = t["EW"]["enter_from_N"], 1 - t["EW"]["enter_from_N"]
    # from the north: left turn = eastbound (WE), right turn = westbound (EW)
    north = max(join["WE"] * nN, join["EW"] * wN + cross * t["cross_from_N"])
    # from the south: left turn = westbound (EW), right turn = eastbound (WE)
    south = max(join["EW"] * wS, join["WE"] * nS + cross * (1 - t["cross_from_N"]))
    y_side = max(north, south) / s
    return y_main / (y_main + y_side), y_main, y_side


def scenario_settings():
    g, cyc, tau = CAL["main_green_share"], CAL["cycle_s"], CAL["tau_s"]
    base = simlib.signal_plan(cyc, g, "uncoordinated")
    gD, y_main, y_side = demand_matched_share()
    retimed = simlib.signal_plan(cyc, gD, "greenwave_WE")
    sc = {
        "A_baseline":          dict(layout="open", plan=base, tsp=False, violators=False),
        "B_buslane":           dict(layout="buslane", plan=base, tsp=False, violators=False),
        "C_buslane_tsp":       dict(layout="buslane", plan=base, tsp=True, violators=False),
        "D_retiming":          dict(layout="open", plan=retimed, tsp=False, violators=False),
        "E_buslane_violation": dict(layout="buslane", plan=base, tsp=False, violators=True),
    }
    info = {"calibrated": {"main_green_share": g, "cycle_s": cyc, "tau_s": tau},
            "D_demand_matched_main_share": round(gD, 3), "D_y_main": round(y_main, 3),
            "D_y_side": round(y_side, 3)}
    return sc, tau, info


def one(job):
    name, seed, s, tau, folder = job
    d = os.path.join(OUT, folder)
    t0 = time.time()
    simlib.run_sim(d, s["layout"], seed, s["plan"], tau, violators=s["violators"], tsp=s["tsp"])
    m = simlib.parse_run(d, seed, COUNTS, keep_files=False)   # vehroute is big: deleted after use
    m["runtime_s"] = round(time.time() - t0)
    return folder, m


def main():
    sc, tau, info = scenario_settings()
    with open(os.path.join(ROOT, "scenario_plans.json"), "w") as fh:
        json.dump({"info": info, "plans": {k: v["plan"] for k, v in sc.items()}}, fh, indent=1)
    print("Scenario settings:", info, flush=True)
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    jobs = []
    # slowest first (C uses TraCI), so the 4 workers finish at about the same time
    for name in sorted(sc, key=lambda n: not sc[n]["tsp"]):
        for seed in C.SCENARIO_SEEDS["value"]:
            jobs.append((name, seed, sc[name], tau, f"{name}_seed{seed}"))
    first = C.SCENARIO_SEEDS["value"][0]
    jobs.append(("A_baseline", first, sc["A_baseline"], tau, f"A_baseline_seed{first}_repeat"))
    with Pool(min(4, os.cpu_count() or 1)) as pool:
        for k, (folder, m) in enumerate(pool.imap_unordered(one, jobs), 1):
            print(f"  [{k}/{len(jobs)}] {folder}: car corridor WE={_f(m['car_corridor_time_min_WE'])} "
                  f"EW={_f(m['car_corridor_time_min_EW'])} min, bus WE={_f(m['bus_corridor_time_min_WE'])} "
                  f"EW={_f(m['bus_corridor_time_min_EW'])} min, not inserted={m['not_inserted']['all']}, "
                  f"teleports={m['teleports']} ({m['runtime_s']} s)", flush=True)


def _f(x):
    return "NA" if x is None else f"{x:.1f}"


if __name__ == "__main__":
    main()
