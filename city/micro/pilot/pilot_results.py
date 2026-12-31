"""Shared by every pilot junction: read the simulator's output files and count what happened."""
import collections
import gzip
import math
import os
import statistics
import sys
import xml.etree.ElementTree as ET

# the overlap test lives with the shared automatic checks
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "checks"))
import overlaps                       # noqa: E402

QUEUE_SPEED = 5 / 3.6       # slower than 5 km/h counts as queueing (ASSUMED threshold)


def read_fcd(path):
    """Yield (time, {id: (x, y, angle, speed, lane, signals)}) for every recorded step."""
    with gzip.open(path) as f:
        for _, el in ET.iterparse(f):
            if el.tag == "timestep":
                yield float(el.get("time")), {
                    v.get("id"): (float(v.get("x")), float(v.get("y")), float(v.get("angle")),
                                  float(v.get("speed")), v.get("lane"), int(v.get("signals", 0)))
                    for v in el.findall("vehicle")}
                el.clear()


def read_tripinfo(path):
    """Per vehicle: when it really entered, when it left (or -1) and its delay."""
    out = {}
    for el in ET.parse(path).getroot().findall("tripinfo"):
        out[el.get("id")] = dict(depart=float(el.get("depart")), arrival=float(el.get("arrival")),
                                 wait=float(el.get("departDelay")), loss=float(el.get("timeLoss")))
    return out


def read_tls(path):
    return [(float(e.get("time")), e.get("state")) for e in ET.parse(path).getroot().findall("tlsState")]


def analyse(J, cars, paths, links, size, stop_xy, lane_shapes, t_from, t_to):
    """Everything the report needs, for the window t_from..t_to (08:00-09:00)."""
    trips = read_tripinfo(paths["trips"])
    move_of = {c[0]: c[2] for c in cars}
    arm_of_edge = {e: a for a, es in J.ARM_EDGES.items() for e in es}
    stop_lane = {l["frm"]: l["i"] for l in links}
    link_of = {(l["frm"], l["move"]): l["i"] for l in links}     # the light of one lane and turn
    crossed_on = collections.Counter()                          # colour -> cars, in the window
    colours = ""
    tls = dict(read_tls(paths["tls"]))

    queue = {a: (0, 0.0, 0.0) for a in J.ARM_EDGES}     # longest: cars, time, metres back
    crossings = collections.defaultdict(list)          # lane -> [(time, was it queued, which green)]
    previous, stopped, served = {}, set(), set()
    green_number, last_colour = collections.Counter(), {}
    finder = overlaps.Finder(size, lane_shapes, sweep=False)     # cars on top of each other, step by step
    stand_since, longest_stand = {}, {}
    for t, veh in read_fcd(paths["fcd"]):
        if not t_from <= t < t_to:
            continue
        state = tls.get(t)
        if state:
            colours = state
            for lane, i in stop_lane.items():
                if state[i] in "Gg" and last_colour.get(lane) not in ("G", "g"):
                    green_number[lane] += 1
                last_colour[lane] = state[i]
        counts, reach = collections.Counter(), collections.Counter()
        for vid, v in veh.items():
            x, y, angle, speed, lane, _ = v
            edge = lane.rsplit("_", 1)[0]
            if edge in getattr(J, "SLIP_EDGES", ()):      # a slip road has no light: on it = served
                served.add(vid)
            if edge.startswith(":") and not edge.startswith(":J_"):    # a lane-adding spot
                edge = J.ADD_SPOTS.get(edge.rsplit("_", 1)[0], edge)
            arm = arm_of_edge.get(edge)
            if speed < QUEUE_SPEED:
                if arm:
                    counts[arm] += 1
                    sx, sy = stop_xy[arm]
                    reach[arm] = max(reach[arm], math.hypot(x - sx, y - sy))
                    stopped.add(vid)
            if speed < 0.1:                            # standing completely still
                stand_since.setdefault(vid, t)
                longest_stand[vid] = max(longest_stand.get(vid, 0), t - stand_since[vid])
            else:
                stand_since.pop(vid, None)
            old = previous.get(vid)
            # crossed the stop line: was on an approach lane last step, now inside the junction
            if old in stop_lane and lane.startswith(":J_"):
                served.add(vid)
                crossings[old].append((t, vid in stopped, green_number[old]))
                # the colour in force during the step in which the car went over the line
                crossed_on[colours[link_of[old, move_of[vid]]]] += 1
            previous[vid] = lane
        for a in queue:
            if counts[a] > queue[a][0]:
                queue[a] = (counts[a], t, reach[a])
        finder.step(t, veh)

    # seconds between queued cars crossing in the same green, skipping the first 3 (slow start)
    discharge = {}
    for lane, rows in sorted(crossings.items()):
        gaps, run = [], collections.Counter()
        for k, (t, queued, green) in enumerate(rows):
            run[green] += 1
            if run[green] > 4 and queued and rows[k - 1][1] and rows[k - 1][2] == green:
                gaps.append(t - rows[k - 1][0])
        if len(gaps) >= 10:
            discharge[lane] = dict(n=len(gaps), median_s=statistics.median(gaps),
                                   mean_s=round(statistics.mean(gaps), 2))

    # cars by turn: scheduled in the window, served (crossed the line in it), and delays
    moves = {}
    for m in J.MOVEMENTS:
        ids = [c[0] for c in cars if c[2] == m and t_from <= c[1] < t_to]
        done = [trips[i] for i in ids if i in trips and trips[i]["arrival"] >= 0]
        moves[m] = dict(
            scheduled=len(ids), served=sum(1 for i in served if move_of[i] == m),
            finished_of_scheduled=len(done),
            mean_delay_finished_s=round(statistics.mean(d["loss"] + d["wait"] for d in done), 1)
            if done else None)

    # the queue outside the modelled road: scheduled but not yet let in
    outside = {}
    for a in J.ARM_EDGES:
        ev = []
        for c in cars:
            if c[2].startswith(a):
                ev.append((c[1], 1))
                if c[0] in trips:
                    ev.append((trips[c[0]]["depart"], -1))
        n = best = 0
        best_t = 0
        for t, d in sorted(ev):
            n += d
            if n > best:
                best, best_t = n, t
        outside[a] = dict(most=best, at_s=best_t, at_end=n)

    # an overlap is a "lane change clip" if one of the two cars was changing lane within 3 seconds
    pairs = finder.pairs()
    overlap_pairs = {p: e["time"] for p, e in pairs.items()}
    clips = {p: t for p, t in overlap_pairs.items() if pairs[p]["clip"]}
    others = {p: t for p, t in overlap_pairs.items() if p not in clips}

    stats = ET.parse(paths["stats"]).getroot()
    entered = [c for c in cars if c[0] in trips]
    finished = [c for c in entered if trips[c[0]]["arrival"] >= 0]
    # every car must be exactly one of: finished, still driving, waiting outside
    totals = dict(scheduled=len(cars), entered=len(entered), finished=len(finished),
                  running=len(entered) - len(finished), waiting_outside=len(cars) - len(entered),
                  teleports=int(stats.find("teleports").get("total")),
                  sumo_collisions=int(stats.find("safety").get("collisions")),
                  crossed_stop_line=sum(crossed_on.values()),
                  crossed_on_yellow=crossed_on["y"], crossed_on_red=crossed_on["r"],
                  overlapping_pairs=len(overlap_pairs), overlaps_during_lane_change=len(clips),
                  overlaps_other=len(others),
                  longest_standstill_s=max(longest_stand.values(), default=0),
                  cars_standing_over_5_min=sum(1 for s in longest_stand.values() if s > 300))
    sumo_counts = stats.find("vehicles")
    totals["sumo_says"] = dict(inserted=int(sumo_counts.get("inserted")),
                               running=int(sumo_counts.get("running")),
                               waiting=int(sumo_counts.get("waiting")))
    examples = [dict(a=a, b=b, time_s=t, lane_change=(a, b) in clips)
                for (a, b), t in list(others.items())[:5] + list(clips.items())[:5]]
    return dict(totals=totals, movements=moves, overlap_examples=examples,
                longest_queue={a: dict(cars=q[0], at_s=q[1], reaches_back_m=round(q[2]))
                               for a, q in queue.items()},
                waiting_outside=outside, discharge=discharge)


def capacity(J, flows, plan, headways=(1.8, 2.0, 2.4)):
    """What the light plan can pass per hour, per turn, against what the model wants to send.

    capacity = lanes x (green seconds / cycle) x (3600 / seconds between cars). Green excludes
    yellow and all red, except where a movement stays green into the next phase. A rough hand
    method, not a simulation result."""
    lengths = J.PLANS[plan]
    out = []
    for move in getattr(J, "SIGNALLED", J.MOVEMENTS):    # turns by slip road have no light
        a, b = move.split("-")
        lanes = sum(b in dests for dests in J.LANE_USE[a])
        lanes = min(lanes, getattr(J, "EXIT_LANES", {}).get(move, lanes))   # lanes that merge
        green = 0
        for k, seconds in enumerate(lengths):
            if move in J.PHASES[k]:
                stays = move in J.PHASES[(k + 1) % len(J.PHASES)]
                green += seconds if stays else seconds - J.YELLOW - J.ALL_RED
        out.append(dict(move=move, lanes=lanes, green_s=green, cycle_s=sum(lengths),
                        wanted_per_h=flows[move],
                        capacity_per_h={str(h): round(lanes * green / sum(lengths) * 3600 / h)
                                        for h in headways}))
    return out
