"""Numbers from a corridor run: the hand capacity table, and what happened to the cars."""
import collections
import gzip
import xml.etree.ElementTree as ET

import build
import corridor as C

HEADWAYS = (1.8, 2.0, 2.4)      # seconds between cars leaving a queue, per lane. ASSUMED range
LOCK_SECONDS = 600              # a car not moving this long = the run is locked. ASSUMED (see README)


def lane_groups(net_path):
    """The queues at the two lights: (light, approach, phase) with their lanes and movements."""
    short = {v: k for k, v in C.ROAD.items()}
    groups = {}
    for light, (node, links) in build.signal_links(net_path).items():
        sets = build.phase_moves(light, links)
        for l in links:
            phase = next(k for k, s in enumerate(sets) if l["move"] in s)
            g = groups.setdefault((light, short[l["a"]], phase), dict(lanes=set(), moves=set()))
            g["lanes"].add(l["frm"])
            g["moves"].add((l["a"], l["b"]))
    return groups


def capacity(net_path, cars, variant="base"):
    """Cars wanted per hour against cars that can pass. An upper bound: it ignores left turns giving
    way, lane changing and blocking from downstream. `cars` is the whole hour of demand."""
    pairs = collections.Counter(p for c in cars for p in zip(c["roads"], c["roads"][1:]))
    cycle, out = C.CYCLES[variant], []
    greens = {light: build.greens(build.phase_lanes(light, links), cycle)
              for light, (_, links) in build.signal_links(net_path).items()}
    for (light, approach, phase), g in sorted(lane_groups(net_path).items()):
        green = greens[light][phase]
        wanted = sum(pairs[m] for m in g["moves"])
        can = [len(g["lanes"]) * green / cycle * 3600 / h for h in HEADWAYS]
        out.append(dict(light=light, approach=approach, phase=C.PHASES[light][phase][0], lanes=len(g["lanes"]),
                        green_s=green, cycle_s=cycle, wanted_per_h=wanted, can_per_h=[round(x) for x in can],
                        wanted_over_can=[round(wanted / x, 2) for x in can]))
    return out


def capacity_text(rows):
    lines = ["approach (phase)".ljust(62) + "lanes green/cycle  wanted/h  can pass/h at 1.8 2.0 2.4 s   ratio"]
    for r in rows:
        name = "%s (%s)" % (C.APPROACH_NAMES[r["approach"]], r["phase"])
        lines.append("%-62s %d   %3d/%3d    %5d     %4d %4d %4d    %.2f %.2f %.2f" % (
            (name, r["lanes"], r["green_s"], r["cycle_s"], r["wanted_per_h"]) + tuple(r["can_per_h"])
            + tuple(r["wanted_over_can"])))
    return "\n".join(lines)


def analyse(net_path, cars, paths, start, end, sim_end):
    """What happened. `cars` = the cut demand; [start, end) = the measured window."""
    wanted = {c["id"]: c for c in cars if c["enter"] < sim_end}
    trips = {t.get("id"): t for t in ET.parse(paths["trips"]).getroot().iter("tripinfo")}
    stats = ET.parse(paths["stats"]).getroot()
    entered = {i: t for i, t in trips.items() if float(t.get("depart")) >= 0}
    finished = {i: t for i, t in entered.items() if float(t.get("arrival")) >= 0}
    mine = [i for i, c in wanted.items() if start <= c["enter"] < end]
    done = [finished[i] for i in mine if i in finished]

    def mid(values):
        return round(sorted(values)[len(values) // 2], 1) if values else None

    # queues at the edge: cars that could not enter at once, by the road they wanted to enter on
    edge = collections.defaultdict(lambda: dict(cars=0, delayed=0, never=0, worst_s=0.0))
    for i, c in wanted.items():
        e = edge[(c["roads"][0], "from inside" if c["starts_here"] else "at the boundary")]
        e["cars"] += 1
        if i in entered:
            wait = float(entered[i].get("departDelay"))
        else:
            e["never"] += 1
            wait = sim_end - c["enter"]
        e["delayed"] += wait > 10
        e["worst_s"] = max(e["worst_s"], round(wait, 1))

    # cars that left each queue at the lights during the window (from the times roads were left)
    passed = collections.Counter()
    for _, el in ET.iterparse(paths["vehroutes"]):
        if el.tag != "vehicle":
            continue
        route = el.find("route") if el.find("route") is not None else el.findall("routeDistribution/route")[-1]
        roads = route.get("edges").split()
        times = [float(t) for t in (route.get("exitTimes") or "").split()]
        for a, b, t in zip(roads, roads[1:], times):
            if start <= t < end:
                passed[(a, b)] += 1
        el.clear()
    served = []
    for (light, approach, phase), g in sorted(lane_groups(net_path).items()):
        served.append(dict(approach=approach, phase=C.PHASES[light][phase][0],
                           passed_per_h=round(sum(passed[m] for m in g["moves"]) * 3600 / (end - start))))

    # where cars stand: the most standing cars seen on each road, one look a minute
    standing, sample = collections.Counter(), {}
    since, longest, locked = {}, 0.0, {}
    opener = gzip.open if paths["fcd"].endswith(".gz") else open
    with opener(paths["fcd"]) as f:
        for _, el in ET.iterparse(f):
            if el.tag != "timestep":
                continue
            t = float(el.get("time"))
            still = {}                              # car -> second it last stopped
            for v in el.findall("vehicle"):
                if float(v.get("speed")) < 0.1:
                    vid = v.get("id")
                    still[vid] = since.get(vid, t)
                    longest = max(longest, t - still[vid])
                    if t - still[vid] >= LOCK_SECONDS:
                        locked.setdefault(vid, (still[vid], v.get("lane")))
            since = still
            if t % 60 == 0:
                now = collections.Counter(v.get("lane").rsplit("_", 1)[0] for v in el.findall("vehicle")
                                          if float(v.get("speed")) < 0.1)
                for road, n in now.items():
                    standing[road] = max(standing[road], n)
                sample[int(t)] = sum(now.values())
            el.clear()

    safety = stats.find("safety")
    return dict(
        demand_total=len(cars), not_in_run=len(cars) - len(wanted), scheduled=len(wanted),
        entered=len(entered), finished=len(finished), waiting_outside=len(wanted) - len(entered),
        teleports=int(stats.find("teleports").get("total")),
        sumo_collisions=int(safety.get("collisions")),
        window=[start, end], window_cars=len(mine), window_finished=len(done),
        window_entered=sum(1 for i in mine if i in entered),
        median_travel_s=mid([float(t.get("duration")) for t in done]),
        median_time_lost_s=mid([float(t.get("timeLoss")) for t in done]),
        median_wait_outside_s=mid([float(entered[i].get("departDelay")) for i in mine if i in entered]),
        served=served,
        entry_roads={"%s (%s)" % k: v for k, v in sorted(edge.items(), key=lambda kv: -kv[1]["delayed"])
                     if v["delayed"]},
        locked_cars=len(locked), longest_standstill_s=longest,
        locked_first=[dict(car=i, since_s=t, lane=l) for i, (t, l) in sorted(locked.items(), key=lambda x: x[1])[:8]],
        most_standing=dict(standing.most_common(15)),
        standing_each_minute=sample)
