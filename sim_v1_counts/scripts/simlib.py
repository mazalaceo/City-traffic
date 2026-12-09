"""
simlib.py - shared tools used by calibrate.py and run_scenarios.py.

  signal_plan(...)  decide green times and offsets for all 7 traffic lights
  run_sim(...)      write the per-run settings files and run SUMO once
  parse_run(...)    read SUMO's output files and compute all the measures

One "run" = one scenario + one random seed + one set of settings. Each run gets
its own folder (e.g. output/scenarios/A_baseline_seed1/) holding:
  vtypes.add.xml      vehicle types (sizes, driver behaviour) for this run
  signals.add.xml     traffic-light programmes for this run
  detectors.add.xml   the virtual TC-7 counting loops
  tripinfo.xml.gz     one line per vehicle (start, end, time lost ...)
  vehroute.xml.gz     for every vehicle, the time it left each road piece
                      (used to time cars through the calibration segment)
  tc7.xml             counts of the virtual TC-7 detector, per hour and lane
  statistics.xml      SUMO's own totals (vehicles loaded/inserted/arrived, teleports)
  log.txt             SUMO's warnings and errors
  metrics.json        all measures computed by parse_run()
"""
import csv
import gzip
import json
import math
import os
import random
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
import config as C  # noqa: E402

LAY = json.load(open(os.path.join(ROOT, "network", "layout.json")))
N = LAY["n_junctions"]
X = LAY["x"]
JUNCTIONS = [f"J{i}" for i in range(1, N + 1)]
GENERAL = ("car", "car_v", "minibus", "light_truck", "heavy_truck")


# =============================================================================
# Traffic lights
# =============================================================================
def _tls_states(net_file):
    """Find, for every junction, which signal heads belong to which movement.

    A 'state string' has one letter per signal head (link): G = green, g = green
    but must give way (e.g. left turn across oncoming traffic), y = amber, r = red,
    s = may go on red after stopping (used for right turns, see config).
    We start from the programme netconvert made and keep its letters; the
    durations and the order of phases are ours.

    Returns {junction: (main_state, side_state, main_left_links)}.
    """
    import sumolib
    net = sumolib.net.readNet(net_file, withPrograms=True)
    out = {}
    for j in JUNCTIONS:
        tls = net.getTLS(j)
        side_links, right_links, main_left = set(), set(), set()
        for in_lane, out_lane, idx in tls.getConnections():
            is_side = in_lane.getEdge().getID()[0] in "NS"
            if is_side:
                side_links.add(idx)
            for con in in_lane.getOutgoing():
                if con.getToLane() == out_lane:
                    if con.getDirection() == "r":
                        right_links.add(idx)
                    if con.getDirection() == "l" and not is_side:
                        main_left.add(idx)
        prog = list(tls.getPrograms().values())[0]
        # netconvert also makes short protected-left phases; we want, for each road,
        # the phase with the MOST green signals (through + right + permitted left).
        main_state = side_state = None
        best_main = best_side = 0
        for ph in prog.getPhases():
            greens = {i for i, ch in enumerate(ph.state) if ch in "Gg"}
            if greens and greens.isdisjoint(side_links) and len(greens) > best_main:
                main_state, best_main = ph.state, len(greens)
            elif greens and greens <= side_links and len(greens) > best_side:
                side_state, best_side = ph.state, len(greens)
        if C.RIGHT_TURN_ON_RED["value"]:
            # Right turns may go during the OTHER road's green after stopping and
            # giving way ('s' in SUMO = "stop, then go if clear").
            main_state = "".join("s" if (i in right_links and ch == "r") else ch
                                 for i, ch in enumerate(main_state))
            side_state = "".join("s" if (i in right_links and ch == "r") else ch
                                 for i, ch in enumerate(side_state))
        out[j] = (main_state, side_state, main_left)
    return out


def _lost_time():
    """Seconds per cycle that are not 'shareable' green: ambers, all-reds and the
    fixed protected left-turn phase."""
    y, ar, lg = C.YELLOW_S["value"], C.ALL_RED_S["value"], C.PROTECTED_LEFT_S["value"]
    return 3 * y + 2 * ar + lg


def signal_plan(cycle, main_share, offsets="uncoordinated"):
    """Green times and offsets for every junction.

    cycle       cycle length in seconds (one full round of all colours)
    main_share  share of the shareable green time given to Peace Avenue through
                traffic (0..1); the side street gets the rest
    offsets     "uncoordinated" = fixed pseudo-random start times (baseline, like
                isolated signals in 2007); "greenwave_WE" = eastbound green wave
    """
    usable = cycle - _lost_time()
    plan = {}
    rng = random.Random(2012)      # fixed: baseline offsets never change between runs
    v = C.GREEN_WAVE_SPEED_KMH["value"] / 3.6
    for j in JUNCTIONS:
        g_main = int(round(main_share * usable))
        g_side = usable - g_main
        if offsets == "uncoordinated":
            off = round(rng.uniform(0, cycle))
        elif offsets == "greenwave_WE":
            # Peace Ave green starts later at each junction further east, by the
            # time a car needs to drive there at the progression speed v
            off = round(((X[j] - X["J1"]) / v) % cycle)
        else:
            off = 0
        plan[j] = {"cycle": cycle, "g_main": g_main, "g_side": g_side, "offset": off}
    return plan


# Phase numbers used by the programme below (also used by bus priority)
PHASE_MAIN_GREEN = 0
PHASE_SIDE_GREEN = 5


def write_signals(path, net_file, plan):
    """Write the traffic-light programmes (SUMO 'tlLogic') for one run.

    Phase order (index):
      0 Peace Ave green (left turns from the pocket may go when there is a gap)
      1 Peace Ave through amber, left-turn pockets still green
      2 protected left turn from both Peace Ave pockets
      3 left-turn amber
      4 all red
      5 side-street green
      6 side-street amber
      7 all red
    """
    states = _tls_states(net_file)
    y, ar, lg = C.YELLOW_S["value"], C.ALL_RED_S["value"], C.PROTECTED_LEFT_S["value"]
    lines = ['<additional>']
    for j, p in plan.items():
        ms, ss, left = states[j]
        amber = lambda s: "".join("y" if ch in "Gg" else ch for ch in s)
        n = len(ms)
        red = "r" * n
        through_amber = "".join("G" if i in left else ("y" if ms[i] in "Gg" else ms[i]) for i in range(n))
        left_only = "".join("G" if i in left else ("s" if ms[i] == "s" else "r") for i in range(n))
        left_amber = "".join("y" if i in left else "r" for i in range(n))
        phases = [(p["g_main"], ms), (y, through_amber), (lg, left_only), (y, left_amber),
                  (ar, red), (p["g_side"], ss), (y, amber(ss)), (ar, red)]
        lines.append(f'  <tlLogic id="{j}" type="static" programID="run" offset="{p["offset"]}">')
        for dur, st in phases:
            lines.append(f'    <phase duration="{dur}" state="{st}"/>')
        lines.append('  </tlLogic>')
    lines.append('</additional>')
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


# =============================================================================
# Vehicle types and detectors
# =============================================================================
def write_vtypes(path, tau, violators=False):
    """Vehicle types. tau = drivers' desired time gap to the car in front (s)."""
    vt = C.VEHICLE_TYPES["value"]
    sigma = C.DRIVER_SIGMA["value"]
    lines = ['<additional>']
    for name, p in vt.items():
        lines.append(f'  <vType id="{name}" vClass="{p["vClass"]}" length="{p["length"]}" '
                     f'accel="{p["accel"]}" decel="{p["decel"]}" sigma="{sigma}" tau="{tau}"/>')
    # "car_v" = a car whose driver WOULD ignore a bus lane. Outside scenario E it
    # is exactly a normal car. In scenario E it gets class "custom1", which the
    # bus lane admits (see build_network.py).
    p = vt["car"]
    vclass = "custom1" if violators else p["vClass"]
    lines.append(f'  <vType id="car_v" vClass="{vclass}" length="{p["length"]}" '
                 f'accel="{p["accel"]}" decel="{p["decel"]}" sigma="{sigma}" tau="{tau}" '
                 f'maxSpeed="{C.SPEED_LIMIT_KMH["value"] / 3.6 * 1.3:.2f}"/>')
    lines.append('</additional>')
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def write_detectors(path):
    """Virtual TC-7 count: one loop per lane, mid-block, both directions, hourly."""
    a, b = C.TC7_DETECTOR_BLOCK["value"]
    lines = ['<additional>']
    for d, edge in (("WE", f"J{a}_J{b}"), ("EW", f"J{b}_J{a}")):
        for lane in range(C.MAIN_LANES["value"]):
            lines.append(f'  <inductionLoop id="TC7_{d}_{lane}" lane="{edge}_{lane}" pos="400" '
                         f'period="3600" file="tc7.xml"/>')
    lines.append('</additional>')
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


# =============================================================================
# Running SUMO
# =============================================================================
def run_sim(run_dir, layout, seed, plan, tau, violators=False, tsp=False):
    """Run SUMO once. layout = 'open' or 'buslane'. Returns the run folder."""
    os.makedirs(run_dir, exist_ok=True)
    net = os.path.join(ROOT, "network", f"{layout}.net.xml")
    write_vtypes(os.path.join(run_dir, "vtypes.add.xml"), tau, violators)
    write_signals(os.path.join(run_dir, "signals.add.xml"), net, plan)
    write_detectors(os.path.join(run_dir, "detectors.add.xml"))
    with open(os.path.join(run_dir, "plan.json"), "w") as fh:
        json.dump({"layout": layout, "seed": seed, "tau": tau, "violators": violators,
                   "tsp": tsp, "signals": plan}, fh, indent=1)
    adds = ",".join([os.path.join(run_dir, "vtypes.add.xml"),
                     os.path.join(ROOT, "demand", "busstops.add.xml"),
                     os.path.join(run_dir, "signals.add.xml"),
                     os.path.join(run_dir, "detectors.add.xml")])
    cmd = ["sumo",
           "--net-file", net,
           "--additional-files", adds,
           "--route-files", os.path.join(ROOT, "demand", f"routes_seed{seed}.rou.xml"),
           "--begin", str(C.SIM_BEGIN["value"]), "--end", str(C.SIM_END["value"]),
           "--seed", str(seed),
           "--tripinfo-output", os.path.join(run_dir, "tripinfo.xml.gz"),
           "--tripinfo-output.write-unfinished", "true",  # vehicles still driving at the end are kept
           "--vehroute-output", os.path.join(run_dir, "vehroute.xml.gz"),
           "--vehroute-output.exit-times", "true",       # time each vehicle left each road piece
           "--statistic-output", os.path.join(run_dir, "statistics.xml"),
           "--log", os.path.join(run_dir, "log.txt"),
           "--time-to-teleport", "300",                  # SUMO default; teleports are counted
           "--no-step-log", "true",
           "--duration-log.statistics", "false"]
    if not tsp:
        subprocess.run(cmd, check=True, cwd=run_dir, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)   # messages are kept in log.txt
    else:
        _run_with_tsp(cmd, run_dir)
    return run_dir


def _run_with_tsp(cmd, run_dir):
    """Run SUMO step by step through TraCI and give buses priority at the lights.

    TraCI is SUMO's remote control: Python asks "where is every bus?" each
    simulated second and can change the traffic lights. The rule (scenario C):
      * A bus within TSP_DETECT_DISTANCE_M of a traffic light on Peace Avenue
        (and not standing at a stop) asks for priority.
      * If Peace Avenue has green: keep it green until the bus is through,
        at most TSP_MAX_EXTENSION_S extra seconds per cycle ("green extension").
      * If the side street has green and has had at least TSP_MIN_SIDE_GREEN_S:
        end the side-street green now ("early green" for Peace Avenue).
    The lights then continue their normal programme. This is the simplest
    common form of bus priority; it is what many cities do with bus detectors.
    """
    import traci
    dist = C.TSP_DETECT_DISTANCE_M["value"]
    max_ext = C.TSP_MAX_EXTENSION_S["value"]
    min_side = C.TSP_MIN_SIDE_GREEN_S["value"]
    traci.start(cmd)
    used_ext = {j: 0.0 for j in JUNCTIONS}
    last_phase = {j: None for j in JUNCTIONS}
    stats = {"extensions": 0, "early_greens": 0, "extension_seconds": 0.0}
    buses = set()
    while traci.simulation.getMinExpectedNumber() > 0 and \
            traci.simulation.getTime() < C.SIM_END["value"]:
        traci.simulationStep()
        now = traci.simulation.getTime()
        for v in traci.simulation.getDepartedIDList():
            if v.startswith("bus."):
                buses.add(v)
        for v in traci.simulation.getArrivedIDList():
            buses.discard(v)
        for j in JUNCTIONS:                     # reset the extension budget each cycle
            ph = traci.trafficlight.getPhase(j)
            if ph != last_phase[j] and ph == PHASE_SIDE_GREEN:
                used_ext[j] = 0.0
            last_phase[j] = ph
        for v in buses:
            if traci.vehicle.isStopped(v):
                continue
            nxt = traci.vehicle.getNextTLS(v)
            if not nxt:
                continue
            j, _link, d, state = nxt[0]
            if d > dist:
                continue
            phase = traci.trafficlight.getPhase(j)
            remaining = traci.trafficlight.getNextSwitch(j) - now
            if phase == PHASE_MAIN_GREEN:
                # time the bus needs to reach the stop line (+2 s to clear it)
                need = d / max(traci.vehicle.getSpeed(v), 3.0) + 2.0
                extra = min(need - remaining, max_ext - used_ext[j])
                if extra > 0.5:
                    traci.trafficlight.setPhaseDuration(j, remaining + extra)
                    used_ext[j] += extra
                    stats["extensions"] += 1
                    stats["extension_seconds"] += extra
            elif phase == PHASE_SIDE_GREEN:
                spent = traci.trafficlight.getSpentDuration(j)
                if spent >= min_side and remaining > 1:
                    traci.trafficlight.setPhaseDuration(j, 0.5)
                    stats["early_greens"] += 1
    traci.close()
    with open(os.path.join(run_dir, "tsp_stats.json"), "w") as fh:
        json.dump(stats, fh, indent=1)


# =============================================================================
# Reading the results
# =============================================================================
def _open(path):
    return gzip.open(path, "rt") if path.endswith(".gz") else open(path)


def geh(model, count):
    """GEH statistic: compares a modelled hourly flow with a counted one.

    GEH = sqrt( 2 (M - C)^2 / (M + C) ). It is like a percentage error that is
    fairer to both small and large flows. Traffic engineers accept a model
    when GEH < 5 for (most) count sites.
    """
    return math.sqrt(2 * (model - count) ** 2 / (model + count)) if model + count > 0 else 0.0


def parse_run(run_dir, seed, counts=None, keep_files=True):
    """Compute every measure for one run and save it to metrics.json."""
    sim_end = C.SIM_END["value"]
    mh = C.MEASURED_HOUR["value"] * 3600
    mh_end = mh + 3600
    # ---- planned vehicles (from our demand table) ----
    planned = {}
    with open(os.path.join(ROOT, "demand", f"demand_seed{seed}.csv")) as fh:
        for r in csv.DictReader(fh):
            planned[r["id"]] = r
    # ---- tripinfo: one line per vehicle that got onto the road ----
    trips = {}
    with _open(os.path.join(run_dir, "tripinfo.xml.gz")) as fh:
        for _, el in ET.iterparse(fh):
            if el.tag == "tripinfo":
                a = el.attrib
                trips[a["id"]] = {"depart": float(a["depart"]), "departDelay": float(a["departDelay"]),
                                  "duration": float(a["duration"]), "timeLoss": float(a["timeLoss"]),
                                  "routeLength": float(a["routeLength"]),
                                  "arrival": float(a["arrival"]), "vaporized": a.get("vaporized", "")}
                el.clear()
    # ---- vehroute: time each car left each road piece ----
    a, b = C.CAL_SEGMENT_JUNCTIONS["value"]
    seg = {"WE": (f"J{a - 1}_J{a}_app", f"J{b - 1}_J{b}_app"),    # J3 stop line -> J5 stop line
           "EW": (f"J{b + 1}_J{b}_app", f"J{a + 1}_J{a}_app")}    # J5 stop line -> J3 stop line
    seg_len_m = X[f"J{b}"] - X[f"J{a}"]
    seg_times = {"WE": [], "EW": []}     # (time entering segment, travel time) for cars
    vr = os.path.join(run_dir, "vehroute.xml.gz")
    with _open(vr) as fh:
        for _, el in ET.iterparse(fh):
            if el.tag == "vehicle":
                if el.get("type") in ("car", "car_v"):
                    r = el.find("route")
                    if r is not None and r.get("exitTimes"):
                        edges = r.get("edges").split()
                        times = [float(t) for t in r.get("exitTimes").split()]
                        ex = dict(zip(edges, times))
                        for d, (e1, e2) in seg.items():
                            if e1 in ex and e2 in ex:
                                seg_times[d].append((ex[e1], ex[e2] - ex[e1]))
                el.clear()
    if not keep_files:
        os.remove(vr)
    # ---- virtual TC-7 detector ----
    tc7 = {}
    for el in ET.parse(os.path.join(run_dir, "tc7.xml")).getroot().iter("interval"):
        d = el.get("id").split("_")[1]
        h = int(round(float(el.get("begin")))) // 3600
        tc7.setdefault(d, {}).setdefault(h, 0)
        tc7[d][h] += int(el.get("nVehContrib"))
    # ---- SUMO statistics ----
    st = ET.parse(os.path.join(run_dir, "statistics.xml")).getroot()
    veh = st.find("vehicles").attrib
    tele = st.find("teleports").attrib
    safety = st.find("safety").attrib
    vts = st.find("vehicleTripStatistics").attrib
    log = open(os.path.join(run_dir, "log.txt")).read()

    # ---- per-vehicle delay, including waiting OUTSIDE the network ----
    # finished vehicles:   delay = time lost while driving + time waiting to get in
    # still driving at end: same, counted up to the end (a lower bound)
    # never got in:        delay = (end of simulation - planned start)  (a lower bound)
    groups = {}
    not_inserted = {"all": 0, "measured_hour": 0}
    unfinished = {"all": 0, "measured_hour": 0}
    for vid, p in planned.items():
        pd = float(p["planned_depart_s"])
        in_mh = mh <= pd < mh_end
        t = trips.get(vid)
        if t is None:
            delay, status = sim_end - pd, "not_inserted"
            not_inserted["all"] += 1
            not_inserted["measured_hour"] += in_mh
        elif t["arrival"] < 0:
            delay, status = t["timeLoss"] + t["departDelay"], "unfinished"
            unfinished["all"] += 1
            unfinished["measured_hour"] += in_mh
        else:
            delay, status = t["timeLoss"] + t["departDelay"], "done"
        grp = "car" if p["type"] in ("car", "car_v") else p["type"]
        for window in (("all",) + (("mh",) if in_mh else ())):
            g = groups.setdefault((window, grp), {"n": 0, "delay_s": 0.0, "n_done": 0,
                                                  "insert_wait_s": 0.0})
            g["n"] += 1
            g["delay_s"] += delay
            g["n_done"] += status == "done"
            g["insert_wait_s"] += (t["departDelay"] if t else sim_end - pd)

    # ---- full-corridor journeys (road end to road end), measured-hour cohort ----
    def corridor(kind, d):
        o, dest = ("W", "E") if d == "WE" else ("E", "W")
        vals, spd = [], []
        for vid, p in planned.items():
            if p["origin"] != o or p["destination"] != dest:
                continue
            if not (mh <= float(p["planned_depart_s"]) < mh_end):
                continue
            if (p["type"] in ("car", "car_v")) != (kind == "car") or (kind == "bus") != (p["type"] == "bus"):
                continue
            t = trips.get(vid)
            if t is None or t["arrival"] < 0:
                continue          # counted separately as not finished
            vals.append(t["departDelay"] + t["duration"])
            spd.append(t["duration"])
        if not vals:
            return None, None, 0
        L = X["E"] - X["W"]
        return (sum(vals) / len(vals), L / (sum(spd) / len(spd)) * 3.6, len(vals))

    m = {"seed": seed}
    for kind in ("car", "bus"):
        for d in ("WE", "EW"):
            tt, sp, n = corridor(kind, d)
            m[f"{kind}_corridor_time_min_{d}"] = None if tt is None else tt / 60
            m[f"{kind}_corridor_speed_kmh_{d}"] = sp
            m[f"{kind}_corridor_n_{d}"] = n
    # segment speeds (cars entering the calibration segment in the calibration window)
    w0, w1 = C.CALIB_WINDOW["value"]
    for d in ("WE", "EW"):
        tt = [x for t0, x in seg_times[d] if w0 <= t0 < w1]
        m[f"seg_n_{d}"] = len(tt)
        m[f"seg_time_s_{d}"] = sum(tt) / len(tt) if tt else None
        m[f"seg_speed_kmh_{d}"] = seg_len_m / (sum(tt) / len(tt)) * 3.6 if tt else None
        # same for the measured hour (08-09), for the scenario tables
        tt8 = [x for t0, x in seg_times[d] if mh <= t0 < mh_end]
        m[f"seg_speed_mh_kmh_{d}"] = seg_len_m / (sum(tt8) / len(tt8)) * 3.6 if tt8 else None
    for d in ("WE", "EW"):
        for h in sorted(tc7.get(d, {})):
            m[f"tc7_{d}_{h:02d}"] = tc7[d][h]
        if counts:
            m[f"geh_{d}_mh"] = geh(tc7[d].get(mh // 3600, 0), counts[d][mh // 3600])
    m["groups"] = {f"{w}|{g}": v for (w, g), v in groups.items()}
    m["not_inserted"] = not_inserted
    m["unfinished"] = unfinished
    m["loaded"] = int(veh["loaded"])
    m["inserted"] = int(veh["inserted"])
    m["running_at_end"] = int(veh["running"])
    m["waiting_at_end"] = int(veh["waiting"])
    m["planned"] = len(planned)
    m["tripinfo_rows"] = len(trips)
    m["arrived"] = sum(1 for t in trips.values() if t["arrival"] >= 0)
    m["teleports"] = int(tele["total"])
    m["teleports_jam"] = int(tele.get("jam", 0))
    m["collisions"] = int(safety.get("collisions", 0))
    m["errors_in_log"] = sum(1 for line in log.splitlines() if line.startswith("Error"))
    m["warnings_in_log"] = sum(1 for line in log.splitlines() if line.startswith("Warning"))
    m["sumo_stat_count"] = int(vts["count"])
    m["sumo_stat_duration_s"] = float(vts["duration"])
    m["sumo_stat_departDelay_s"] = float(vts["departDelay"])
    m["sumo_stat_timeLoss_s"] = float(vts["timeLoss"])
    m["sumo_stat_routeLength_m"] = float(vts["routeLength"])
    # our own averages over ARRIVED vehicles, for comparison with SUMO's statistics
    done = [t for t in trips.values() if t["arrival"] >= 0]
    m["ours_avg_duration_s"] = sum(t["duration"] for t in done) / max(len(done), 1)
    m["ours_avg_departDelay_s"] = sum(t["departDelay"] for t in done) / max(len(done), 1)
    m["ours_avg_timeLoss_s"] = sum(t["timeLoss"] for t in done) / max(len(done), 1)
    m["last_arrival_s"] = max((t["arrival"] for t in done), default=0)
    # measured-hour throughput: vehicles that FINISHED their trip between 08:00 and 09:00
    m["arrived_in_measured_hour"] = sum(1 for t in done if mh <= t["arrival"] < mh_end)
    # average speed of all vehicles while on the road (measured-hour cohort, finished)
    dist = dur = 0.0
    for vid, p in planned.items():
        t = trips.get(vid)
        if t and t["arrival"] >= 0 and mh <= float(p["planned_depart_s"]) < mh_end:
            dist += t["routeLength"]
            dur += t["duration"]
    m["avg_speed_on_road_kmh_mh"] = dist / dur * 3.6 if dur else None
    with open(os.path.join(run_dir, "metrics.json"), "w") as fh:
        json.dump(m, fh, indent=1)
    return m
