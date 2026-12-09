"""
Step 2: create the traffic (who drives where, and when) from the REAL 2012 counts.

The numbers come from ../data via scripts/data_inputs.py (nothing typed in):
  - how many vehicles per hour per direction: TC-7 count, 07:00-10:00
  - what kind of vehicles (car / minibus / large bus / light truck / heavy truck):
    TC-7 16-hour class totals (the hourly split by class is not published, so
    the 16-hour share is used for every hour - an ASSUMPTION)
  - how many turn off / join / cross at each junction: IS-3 (Peace Ave x Narni St)
    turning proportions for that hour, used at ALL junctions (ASSUMPTION)

How the flows are balanced (so the virtual TC-7 detector should see the count)
----------------------------------------------------------------------------
Think of one direction, e.g. eastbound, with Q vehicles per hour counted at TC-7.
  1. Large buses (share b of Q) run the whole corridor from end to end.
  2. The other vehicles, G = Q x (1 - b), enter at the west end of the road.
  3. At every junction a share p of the eastbound vehicles turns off into a side
     street (p = IS-3 right-turn + left-turn share for that hour).
  4. At the same junction exactly the same number, G x p per hour, JOINS from
     the side streets (split north/south like at IS-3).
  => every block of the model road carries the same Q vehicles per hour, which is
     what TC-7 counted. (At the real IS-3 the joining and leaving numbers are not
     equal; we chose equal ones so that one count can describe the whole road.)
  5. Side-street traffic that crosses Peace Avenue straight over is added in the
     IS-3 ratio (crossing vehicles per vehicle turning onto Peace Avenue).

Each vehicle's start time is random (a "Poisson" stream, like real arrivals),
drawn with Python's random generator started from the seed number. The SAME
seed gives EXACTLY the same vehicles, so every scenario sees identical traffic.
Buses run at regular intervals.

Writes, for each seed N:
  demand/routes_seedN.rou.xml   the vehicles for SUMO
  demand/demand_seedN.csv       the same list in plain table form (id, type,
                                planned start time, origin, destination) - used
                                to find vehicles that never got onto the road
and once:
  demand/busstops.add.xml       bus stop positions
  demand/demand_summary.csv     expected vehicles per hour, by origin type
"""
import csv
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import config as C        # noqa: E402
import data_inputs as D   # noqa: E402

DEM = os.path.join(ROOT, "demand")
os.makedirs(DEM, exist_ok=True)
LAY = json.load(open(os.path.join(ROOT, "network", "layout.json")))
N = LAY["n_junctions"]
J = [f"J{i}" for i in range(1, N + 1)]

COUNTS = D.hourly_counts()
SHARES = D.class_shares()
TURNS = {h: D.turning_shares(h) for h in C.DEMAND_HOURS["value"]}
GENERAL_TYPES = ["car", "minibus", "light_truck", "heavy_truck"]


# ---------------------------------------------------------------------------
# Route helpers: list of edges between two points of Peace Avenue
# ---------------------------------------------------------------------------
def main_path(direction, start_idx, end_idx):
    """Edges along Peace Ave from main point index start_idx to end_idx.

    Points are numbered 0=W, 1=J1, ..., N=JN, N+1=E.
    """
    names = LAY["names"]
    step = 1 if direction == "WE" else -1
    out = []
    for i in range(start_idx, end_idx, step):
        a, b = names[i], names[i + step]
        out += [f"{a}_{b}"] if b in ("W", "E") else [f"{a}_{b}", f"{a}_{b}_app"]
    return out


def od_flows(hour):
    """All origin->destination flows (vehicles/hour) for general traffic in one hour.

    Returns a list of (origin_label, destination_label, edges, vehicles_per_hour, direction).
    """
    t = TURNS[hour]
    flows = []
    for d in ("WE", "EW"):
        Q = COUNTS[d][hour]
        G = Q * (1 - SHARES[d]["bus"])               # general (non-bus) traffic on each block
        p_right, p_left = t[d]["leave_right"], t[d]["leave_left"]
        p = p_right + p_left                          # share leaving at each junction
        # junctions in driving order and the side street that is on the right/left
        order = list(range(1, N + 1)) if d == "WE" else list(range(N, 0, -1))
        right_side, left_side = ("S", "N") if d == "WE" else ("N", "S")
        end_from, end_to = (0, N + 1) if d == "WE" else (N + 1, 0)
        # Origins: the road end (G per hour) and, at every junction, side streets (G*p)
        origins = [("end", None, G)]
        for k in order:
            join = G * p
            origins.append(("N", k, join * t[d]["enter_from_N"]))
            origins.append(("S", k, join * (1 - t[d]["enter_from_N"])))
        for side, k, rate in origins:
            if side == "end":
                first_pos, prefix, olab = 0, [], "W" if d == "WE" else "E"
            else:
                first_pos = order.index(k) + 1          # first junction still ahead
                prefix, olab = [f"{side}{k}_J{k}"], f"{side}{k}"
            survive = 1.0
            for pos in range(first_pos, len(order)):
                k2 = order[pos]
                start_idx = end_from if side == "end" else k
                for turn_side, share in ((right_side, p_right), (left_side, p_left)):
                    vph = rate * survive * share
                    edges = prefix + main_path(d, start_idx, k2) + [f"J{k2}_{turn_side}{k2}"]
                    flows.append((olab, f"{turn_side}{k2}", edges, vph, d))
                survive *= (1 - p)
            start_idx = end_from if side == "end" else k
            edges = prefix + main_path(d, start_idx, end_to)
            flows.append((olab, "E" if d == "WE" else "W", edges, rate * survive, d))
    # Side streets crossing Peace Avenue straight over
    for k in range(1, N + 1):
        turning_on = sum(COUNTS[d][hour] * (1 - SHARES[d]["bus"]) *
                         (t[d]["leave_right"] + t[d]["leave_left"]) for d in ("WE", "EW"))
        cross = turning_on * t["cross_ratio"]
        flows.append((f"N{k}", f"S{k}", [f"N{k}_J{k}", f"J{k}_S{k}"], cross * t["cross_from_N"], "NS"))
        flows.append((f"S{k}", f"N{k}", [f"S{k}_J{k}", f"J{k}_N{k}"], cross * (1 - t["cross_from_N"]), "SN"))
    return flows


def bus_stops():
    """One stop per direction in every block between two junctions, kerb lane."""
    pos = C.BUS_STOP_POSITION_M["value"]
    length = C.BUS_STOP_LENGTH_M["value"]
    stops = {"WE": [], "EW": []}
    for i in range(1, N):
        stops["WE"].append(f"J{i}_J{i + 1}")
        stops["EW"].insert(0, f"J{i + 1}_J{i}")   # westbound buses meet these in reverse order
    lines = ['<additional>']
    for d in stops:
        for e in stops[d]:
            lines.append(f'  <busStop id="stop_{e}" lane="{e}_0" startPos="{pos:.0f}" '
                         f'endPos="{pos + length:.0f}"/>')
    lines.append('</additional>')
    with open(os.path.join(DEM, "busstops.add.xml"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return stops


def make(seed, stops):
    rng = random.Random(seed)
    vehicles = []          # (depart, id, type, route_id, origin, destination)
    routes = {}            # route_id -> edges
    violator_share = C.VIOLATION_SHARE["value"]
    for h in C.DEMAND_HOURS["value"]:
        t0, t1 = h * 3600, (h + 1) * 3600
        for olab, dlab, edges, vph, d in od_flows(h):
            if vph <= 0:
                continue
            rid = f"r_{olab}_{dlab}"
            routes[rid] = edges
            # Poisson arrivals: waiting times between vehicles are exponential
            t = t0 + rng.expovariate(vph / 3600.0)
            while t < t1:
                # which kind of vehicle? same shares as the 16-hour count
                shares = SHARES[d] if d in ("WE", "EW") else SHARES["WE"]
                weights = [shares[g] for g in GENERAL_TYPES]
                vtype = rng.choices(GENERAL_TYPES, weights=weights)[0]
                # Decide now (for every car, in every scenario) whether this driver
                # would ignore a bus lane. Only scenario E uses this flag, but
                # drawing it always keeps the random numbers identical everywhere.
                violator = rng.random() < violator_share
                if vtype == "car" and violator:
                    vtype = "car_v"      # identical to "car" except in scenario E
                vehicles.append((round(t, 1), vtype, rid, olab, dlab))
                t += rng.expovariate(vph / 3600.0)
        # Large buses: regular intervals from each end, start offset random
        for d in ("WE", "EW"):
            n_bus = COUNTS[d][h] * SHARES[d]["bus"]
            headway = 3600.0 / n_bus
            t = t0 + rng.uniform(0, headway)
            rid = f"bus_{d}"
            routes[rid] = main_path(d, 0 if d == "WE" else N + 1, N + 1 if d == "WE" else 0)
            while t < t1:
                vehicles.append((round(t, 1), "bus", rid, "W" if d == "WE" else "E",
                                 "E" if d == "WE" else "W"))
                t += headway

    vehicles.sort(key=lambda v: v[0])
    lines = ['<routes>', '  <!-- Generated by scripts/make_demand.py from 2012 counts. '
             'Vehicle types are defined per scenario in output/<run>/vtypes.add.xml -->']
    for rid, edges in sorted(routes.items()):
        if rid.startswith("bus_"):
            d = rid[4:]
            lines.append(f'  <route id="{rid}" edges="{" ".join(edges)}">')
            for e in stops[d]:
                lines.append(f'    <stop busStop="stop_{e}" duration="{C.BUS_DWELL_S["value"]}"/>')
            lines.append('  </route>')
        else:
            lines.append(f'  <route id="{rid}" edges="{" ".join(edges)}"/>')
    rows = []
    for n, (dep, vtype, rid, olab, dlab) in enumerate(vehicles):
        vid = f"{vtype}.{n}"
        lane = 'departLane="0"' if vtype == "bus" else 'departLane="best"'
        lines.append(f'  <vehicle id="{vid}" type="{vtype}" route="{rid}" depart="{dep:.1f}" '
                     f'{lane} departSpeed="max"/>')
        rows.append({"id": vid, "type": vtype, "planned_depart_s": dep,
                     "origin": olab, "destination": dlab, "route": rid})
    lines.append('</routes>')
    with open(os.path.join(DEM, f"routes_seed{seed}.rou.xml"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(DEM, f"demand_seed{seed}.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def write_summary():
    """Expected (average) vehicles per hour, so the README can show them."""
    out = []
    for h in C.DEMAND_HOURS["value"]:
        fl = od_flows(h)
        main_entry = sum(v for o, _, _, v, d in fl if o in ("W", "E"))
        side_entry = sum(v for o, _, _, v, d in fl if o[0] in "NS" and d in ("WE", "EW"))
        cross = sum(v for *_, v, d in fl if d in ("NS", "SN"))
        buses = sum(COUNTS[d][h] * SHARES[d]["bus"] for d in ("WE", "EW"))
        out.append({"hour": f"{h:02d}:00-{h + 1:02d}:00",
                    "TC7_count_WE": COUNTS["WE"][h], "TC7_count_EW": COUNTS["EW"][h],
                    "general_from_road_ends": round(main_entry), "joining_from_side_streets": round(side_entry),
                    "crossing_side_to_side": round(cross), "large_buses": round(buses),
                    "total_vehicles": round(main_entry + side_entry + cross + buses)})
    with open(os.path.join(DEM, "demand_summary.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    return out


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1:]] or (C.SCENARIO_SEEDS["value"] + C.CALIB_SEEDS["value"])
    stops = bus_stops()
    for row in write_summary():
        print(row)
    for s in seeds:
        print(f"seed {s}: {make(s, stops)} vehicles")
    # (inputs_used.csv is written by data_inputs.py, which reads every input -
    #  counts AND travel times - so it is not rewritten here.)
