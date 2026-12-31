"""Blocked legal turns: a turn that cars need gets no, or almost no, cars through ("service loss").

The rule and every number in it are a PROVISIONAL draft, not adopted by the owner.  In short, per turn and per
seed (a seed fixes the simulator's dice; three are needed):
  - count only 5-minute windows in which a queue stood for at least half the time;
  - the floor is 1 car per 2 greens the queue was given (no light: 1 car per 80 s);
  - loss = all three seeds below the floor, and clearly so.
No turn here has been confirmed legal on the street, so every answer says "legality unconfirmed".
"""
import collections
import math

import runfiles
from netfile import Net
from runfiles import Missing, result
from signals import PERMITTED

WINDOW = 300            # s
QUEUED_SECONDS = 150    # a window counts if a queue stood this long in it
SLOW = 2.0              # m/s, "queued"
STANDING = 0.1          # m/s
CREEP = 2.0             # m; moving less than this is still the same wait, as in stuck.py (ASSUMED)
AT_LINE = 5.0           # m, front car "at the stop line"
CAR_LEN, NEED_SPACE = 5.0, 7.5
MIN_DEMAND = 10         # cars scheduled
PER_GREEN = 2           # greens per car
SECONDS_PER_CAR = 80    # used when a turn has no light
LONG_WAIT = 300         # s, alert only
LESS = 0.9              # alert only: more than 10 % fewer cars than the unchanged version
LESS_MIN = 30           # ... if the unchanged version had at least this many
JAM_AFTER = 600         # s: no car at all through the junction this long at the end = jam
SEEDS = 3


ONE_SECOND = 40.0     # m; a next road shorter than this can be crossed within one second (ASSUMED)


def upper(n):
    """One-sided 95 % upper limit of a count of n cars (Poisson), found by halving."""
    def chance(m):
        return sum(math.exp(-m + k * math.log(m) - math.lgamma(k + 1)) for k in range(n + 1))
    lo, hi = max(n, .01), n * 2 + 10
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if chance(mid) > .05 else (lo, mid)
    return hi


def judge(seeds, demand, jam, every=None):
    """seeds: per seed dict(windows=[dict(qs, cars, perm, greens)], exit_share).  Returns (verdict, cars, floors).

    every=None uses the counted greens (or 80 s without a light); a number uses 1 car per that many seconds.
    """
    counted = [[w for w in s["windows"] if w["qs"] >= QUEUED_SECONDS] for s in seeds]
    cars = [sum(w["cars"] for w in x) for x in counted]
    perm = [sum(w["perm"] for w in x) for x in counted]
    floors = []
    for x, p in zip(counted, perm):
        greens = len(set().union(*(w["greens"] for w in x)) if x else set())
        if every:
            floors.append(p / every)
        else:
            floors.append(greens / PER_GREEN if greens else p / SECONDS_PER_CAR)
    if demand < MIN_DEMAND:
        return "NOT DEMANDED", cars, floors
    if jam:
        return "INCONCLUSIVE jam", cars, floors
    enough = len(seeds) >= SEEDS
    if all(len(x) >= 2 for x in counted) and sum(perm) == 0 and sum(cars) == 0:
        return ("SERVICE LOSS signal" if enough else "INCONCLUSIVE needs 3 seeds"), cars, floors
    if any(s["exit_share"] > .5 for s in seeds):
        return "INCONCLUSIVE exit blocked", cars, floors
    if any(f < 3 for f in floors):
        label = " (no lasting queue)" if any(not x for x in counted) else ""
        return "INCONCLUSIVE too little green" + label, cars, floors
    if not enough:
        return "INCONCLUSIVE needs 3 seeds", cars, floors
    low = [c < f for c, f in zip(cars, floors)]
    if all(low):
        return ("SERVICE LOSS" if upper(sum(cars)) < sum(floors) else "INCONCLUSIVE near floor"), cars, floors
    return ("INCONCLUSIVE seeds differ" if any(low) else "ABOVE FLOOR"), cars, floors


def turns_of(net, junctions=None):
    """{(from road, to road): [links]} at the chosen junctions (default: every junction with a light)."""
    if junctions is None:
        junctions = {k["junction"] for k in net.links if k["tl"]}
    turns = collections.defaultdict(list)
    for k in net.links:
        if k["junction"] in junctions and not k["crossing"] and k["chain"]:
            turns[(k["frm"], k["to"])].append(k)
    return turns


def measure(net, frames, lights, routes, turns):
    """Watch one run second by second.  Returns {turn: what happened to it} and the last pass of each junction."""
    links = [k for ks in turns.values() for k in ks]
    inside = {lane: k for k in net.links for lane in k["chain"]}
    connected = {(k["frm"], k["to"]) for k in net.links}
    length = {l["edge"]: l["length"] for l in net.lanes.values()}

    # where a car can still be waiting for this link: its lane, and the waiting spot inside a two-step turn
    wait_lanes = {id(k): {k["from_lane"]} | ({k["chain"][0]} if len(k["chain"]) > 1 else set()) for k in links}
    onward, after = {}, {}                          # (lane, next road) -> lanes after it; inside lane -> next one
    for k in net.links:
        path = k["chain"] + [k["to_lane"]]
        onward.setdefault((k["from_lane"], k["to"]), path)
        after.update(zip(path, path[1:]))

    out = {turn: dict(windows={}, blocked=0, waiting=0, through=0, max_wait=0) for turn in turns}
    last_pass = {k["junction"]: None for k in links}
    cursor, before, queued_before, episodes = {}, {}, set(), {}
    green_no, was_green = collections.Counter(), {}

    def window(turn, t):
        return out[turn]["windows"].setdefault(int(t // WINDOW), dict(qs=0, cars=0, perm=0, greens=set()))

    def letter(state, k):
        if not k["tl"]:
            return "O"                                                      # no light: always allowed
        letters = state.get(k["tl"]) or ""
        if not 0 <= k["li"] < len(letters):
            raise Missing(f"missing signal for link {k['li']} at light {k['tl']}")
        return letters[k["li"]]

    from_lane = {}                                          # (turn, lane) -> the link that starts on that lane
    for turn, ks in turns.items():
        for k in ks:
            from_lane.setdefault((turn, k["from_lane"]), k)
    lights_used = {k["tl"] for k in links if k["tl"]}

    first_t = previous_t = None
    for t, cars in frames:
        first_t = t if first_t is None else first_t
        if previous_t is not None and t - previous_t != 1:
            raise Missing("the position file must hold every car every whole second")
        previous_t = t
        state = lights.get(t, {})
        missing = lights_used - set(state)
        if missing:                                         # never guess "red" for a light we did not record
            raise Missing(f"tls_states.xml has no state at second {t:.0f} for light {sorted(missing)[0]}")
        for k in links:
            now = k["tl"] is not None and letter(state, k) in "Gg"
            if now and not was_green.get(id(k)):
                green_no[id(k)] += 1
            was_green[id(k)] = now

        on_lane = collections.defaultdict(list)
        for v, c in cars.items():
            on_lane[c["lane"]].append(v)
        for ids in on_lane.values():
            ids.sort(key=lambda v: -cars[v]["pos"])                         # front car first

        # Count completed turns along the route. A split turn can still be waiting inside.
        now_at, progress = {}, {}
        for v, c in cars.items():
            lane, route = c["lane"], routes.get(v)
            if not route:
                continue
            old = before.get(v)
            start = cursor.get(v, 0)
            # A car that changes lane inside the junction is still making the same turn.
            if old and old[1] in inside and not (
                    lane in inside and runfiles.turn_of(inside[lane]) == runfiles.turn_of(inside[old[1]])):
                start += 1
            i = cursor[v] = runfiles.route_index(route, start, lane, inside)
            passed = i
            if lane in inside:
                k = inside[lane]
                if len(k["chain"]) == 1 or lane != k["chain"][0]:
                    passed += 1
                if (k["frm"], k["to"]) in turns:
                    now_at[v] = k
            elif i + 1 < len(route):
                turn = (route[i], route[i + 1])
                if turn in turns:
                    now_at[v] = from_lane.get((turn, lane), turns[turn][0])
            progress[v] = (passed, lane, i)
            if not old:
                continue
            before_count, before_lane, before_index = old
            if passed <= before_count:
                continue
            # Skip apparent lifts over whole long roads.
            end = i + 1 if lane in inside else i
            skipped = route[before_index + 1:end]
            if any(e not in length for e in skipped):
                raise Missing(f"unknown road on the route of {v}")
            if sum(length[e] for e in skipped) >= ONE_SECOND:
                continue
            for j in range(before_count, passed):
                turn = (route[j], route[j + 1])
                if turn not in connected:
                    raise Missing(f"no connection for {v} from {turn[0]} to {turn[1]}")
                if turn not in turns:
                    continue
                out[turn]["through"] += 1
                last_pass[turns[turn][0]["junction"]] = t
                if j == before_count and turn in queued_before and any(
                        before_lane in wait_lanes[id(k)] for k in turns[turn]):
                    window(turn, t)["cars"] += 1
        before = progress

        # queues and the greens they are given
        line_up = {}                                        # (lane, turn) -> its cars, front car first
        for lane, ids in on_lane.items():
            for v in ids:
                k = now_at.get(v)
                if k:
                    line_up.setdefault((lane, k["frm"], k["to"]), []).append(v)
        queued, seen = set(), set()
        for k in links:
            turn = (k["frm"], k["to"])
            if (turn, k["from_lane"]) in seen:
                continue
            seen.add((turn, k["from_lane"]))
            here = line_up.get((k["from_lane"],) + turn, [])
            inner = [v for v in on_lane.get(k["chain"][0], []) if now_at[v]["to"] == k["to"]] if len(k["chain"]) > 1 else []
            if not any(cars[v]["speed"] < SLOW for v in here + inner):
                continue
            queued.add(turn)
            front = now_at[(inner or here)[0]]
            if inner or letter(state, front) in PERMITTED:
                w = window(turn, t)
                w["perm"] += 1
                if front["tl"] and letter(state, front) in "Gg":
                    w["greens"].add((k["from_lane"], green_no[id(front)]))
        for turn in queued:
            window(turn, t)["qs"] += 1
        queued_before = queued

        # the car at the head of each lane: how long it stands, and is its way out full?
        def exit_full(k, v):
            route, lane, room = routes.get(v, []), k["to_lane"], 0.0
            i = cursor.get(v, 0)
            j = route.index(k["to"], i) if k["to"] in route[i:] else len(route) - 1
            for _ in range(8):
                ids = [u for u in on_lane.get(lane, []) if u != v]
                if ids:
                    last = cars[ids[-1]]
                    return room + last["pos"] - CAR_LEN < NEED_SPACE and last["speed"] < SLOW
                room += net.lanes[lane]["length"]
                if room >= NEED_SPACE:
                    return False
                if lane.startswith(":"):
                    lane = after.get(lane)
                else:
                    if j + 1 >= len(route):
                        return False
                    path = onward.get((lane, route[j + 1]))
                    lane = path[0] if path else None
                    j += 1
                if lane is None:
                    return False
            return False

        heads = {}
        for k in links:
            if len(k["chain"]) > 1:
                ids = [v for v in on_lane.get(k["chain"][0], []) if now_at[v]["from_lane"] == k["from_lane"]]
                if ids:
                    heads[(ids[0], k["chain"][0])] = now_at[ids[0]]
            line = on_lane.get(k["from_lane"])
            if line and line[0] in now_at and net.lanes[k["from_lane"]]["length"] - cars[line[0]]["pos"] <= AT_LINE:
                heads[(line[0], k["from_lane"])] = now_at[line[0]]
        episodes = {key: start for key, start in episodes.items() if key in heads}
        for (v, place), k in heads.items():
            # Rolling forward a little is still the same wait.
            start, at = episodes.get((v, place), (t, cars[v]["pos"]))
            if abs(cars[v]["pos"] - at) > CREEP:
                episodes.pop((v, place), None)
                start, at = t, cars[v]["pos"]
            if cars[v]["speed"] >= STANDING:
                continue
            episodes[(v, place)] = start, at
            turn = (k["frm"], k["to"])
            out[turn]["max_wait"] = max(out[turn]["max_wait"], t - start)
            if place.startswith(":") or letter(state, k) in PERMITTED:
                out[turn]["waiting"] += 1
                out[turn]["blocked"] += int(exit_full(k, v))
    for row in out.values():
        row["exit_share"] = row["blocked"] / row["waiting"] if row["waiting"] else 0.0
        row["windows"] = [row["windows"][i] for i in sorted(row["windows"])
                          if first_t <= i * WINDOW and (i + 1) * WINDOW <= previous_t + 1]
    return out, last_pass, first_t


def _one_run(net, run_dir, route_files, junctions):
    """Everything the rule needs from one run folder."""
    steps = runfiles.summary(run_dir)
    used = runfiles.options_used(runfiles.find(run_dir, "summary.xml"))
    if not used.get("seed", "").isdigit() or used.get("random") == "true":
        raise Missing("need a recorded numeric seed in summary.xml")
    seed = int(used["seed"])
    cars = runfiles.routes(route_files)
    driven = runfiles.driven_routes(run_dir)
    if driven.keys() - cars.keys():
        raise Missing("recorded cars are missing from the schedule")
    if runfiles.options_used(runfiles.find(run_dir, "vehroutes.xml")).get("vehroute-output.write-unfinished") != "true":
        raise Missing("need --vehroute-output.write-unfinished true, or the cars that are stuck are invisible")
    turns = turns_of(net, junctions)
    controlled = any(k["tl"] for ks in turns.values() for k in ks)
    lights = runfiles.light_states(run_dir) if controlled else {}
    for name in ["vehroutes.xml", "fcd.xml"] + (["tls_states.xml"] if controlled else []):
        options = runfiles.options_used(runfiles.find(run_dir, name))
        if options.get("seed", used["seed"]) != used["seed"] or options.get("random") == "true":
            raise Missing(f"{name} does not match seed {seed} in summary.xml")
    routes = {v: edges for v, (_, edges) in cars.items() if edges}
    routes.update(driven)

    def recorded():
        for t, frame in runfiles.checked_frames(run_dir, steps, 1):
            for v in frame:
                if not routes.get(v) or v not in driven:
                    raise Missing(f"no route for recorded car {v}")
                if cars[v][0] > t:
                    raise Missing(f"car {v} recorded before its scheduled departure")
            yield t, frame

    seen, last_pass, begin = measure(net, recorded(), lights, routes, turns)
    if begin is None:
        raise Missing("the position file is empty")
    end = steps[-1]["time"]          # demand is counted over the part of the run that was recorded
    demand, trips = collections.Counter(), {}
    for v, (depart, edges) in cars.items():
        edges = edges or driven.get(v, [])
        if steps[0]["time"] <= depart <= end:
            if not edges:
                raise Missing(f"unknown turn demand: no planned or driven route for due car {v}")
            if any(e not in net.edges for e in edges):
                raise Missing(f"unknown road on the scheduled route of {v}")
            if len(edges) > 1:
                trips[v] = depart, edges
            if depart >= begin:
                demand.update(set(zip(edges, edges[1:])))
    jammed = {j for j, t in last_pass.items() if t is None or t < end - JAM_AFTER}
    return dict(seen=seen, demand=demand, jammed=jammed, turns=turns, teleports=int(steps[-1].get("teleports", 0)),
                seed=seed, trips=trips, times=(steps[0]["time"], begin, end, float(used.get("step-length", 1))))


def signal_group(net, turns, turn):
    """The other turns that have green in some same phase as this one."""
    mine = [k for k in turns[turn] if k["tl"]]
    group = set()
    for prog in net.programs:
        for ph in prog["phases"]:
            for k in mine:
                if k["tl"] == prog["tl"] and ph["state"][k["li"]] in "Gg":
                    group |= {t for t, ks in turns.items() for o in ks
                              if o["tl"] == k["tl"] and ph["state"][o["li"]] in "Gg"}
    return sorted(group - {turn})


def check_service(net, run_dirs, route_files, control_dirs=(), control_net=None, control_routes=None, junctions=None):
    """net + run_dirs (one per seed) are the version being judged; control_* is the unchanged version."""
    try:
        net = net if isinstance(net, Net) else Net(net)
        files = runfiles.per_run(route_files, len(run_dirs))        # arrivals may differ from seed to seed
        runs = [_one_run(net, d, r, junctions) for d, r in zip(run_dirs, files)]
        numbers = {r["seed"] for r in runs}
        if not runs or len(numbers) != len(runs):
            raise Missing("need runs with distinct recorded seeds")
        if len({r["times"] for r in runs}) != 1:
            raise Missing("need the same recording times for each seed")
        base = []
        if control_dirs:
            if len(control_dirs) != len(runs):
                raise Missing("need one control run for each seed")
            base_net = net if control_net is None else Net(control_net)
            base_files = runfiles.per_run(control_routes or route_files, len(control_dirs))
            base = [_one_run(base_net, d, r, junctions) for d, r in zip(control_dirs, base_files)]
            controls = {r["seed"]: r for r in base}
            if controls.keys() != numbers:
                raise Missing("control seeds must be distinct and match the runs")
            for r in runs:
                old = controls[r["seed"]]
                if old["times"] != r["times"] or old["trips"] != r["trips"]:
                    raise Missing(f"seed {r['seed']}: control must match recording times and scheduled turn trips")
    except Missing as why:
        return result("blocked turns", "INCONCLUSIVE", [str(why)])

    turns = runs[0]["turns"]
    if not turns:
        return result("blocked turns", "INCONCLUSIVE", ["no junction with a light here; name one with --junction"])
    teleports = sum(r["teleports"] for r in runs + base)
    rows, alerts, tally = [], [], collections.Counter()
    for turn in sorted(turns):
        name = f"{turn[0]} -> {turn[1]}"
        seeds = [r["seen"][turn] for r in runs]
        demand = min(r["demand"][turn] for r in runs)
        junction = turns[turn][0]["junction"]
        jam = any(junction in r["jammed"] for r in runs + base if turn in r["turns"])
        verdict, cars, floors = judge(seeds, demand, jam)
        if teleports and verdict != "NOT DEMANDED":
            verdict = "INCONCLUSIVE teleports (the rule needs teleporting off)"
        old = [r["seen"][turn] for r in base if turn in r["seen"]]
        if verdict.startswith("SERVICE LOSS"):
            status = "FAIL"
        elif verdict == "INCONCLUSIVE exit blocked" and old and all(o["exit_share"] <= .5 for o in old):
            status = "INSPECT"        # the exit is NEWLY blocked: look at the whole signal group
        elif verdict.startswith("INCONCLUSIVE"):
            status = "INCONCLUSIVE"
        else:
            status = "PASS"
        row = dict(turn=name, status=status, verdict=verdict, scheduled=demand, cars=cars,
                   floor=[round(f, 1) for f in floors], exit_blocked=[round(s["exit_share"], 2) for s in seeds],
                   other_floors={f"1 per {e} s": judge(seeds, demand, jam, e)[0] for e in (160, 40)})
        if status == "INSPECT":
            row["signal_group"] = [f"{a} -> {b}" for a, b in signal_group(net, turns, turn)]
        rows.append(row)
        tally[status if verdict != "NOT DEMANDED" else "not demanded"] += 1

        wait = max(s["max_wait"] for s in seeds)
        if wait >= LONG_WAIT and not (old and max(o["max_wait"] for o in old) >= LONG_WAIT):
            alerts.append(f"ALERT {name}: a car waited {wait:.0f} s at the front")
        if old:
            now, was = sum(s["through"] for s in seeds), sum(o["through"] for o in old)
            if was >= LESS_MIN and now < LESS * was:
                alerts.append(f"ALERT {name}: {now} cars through, unchanged version {was}")

    lines = [f"{len(turns)} turns looked at, {len(runs)} seed(s); legality unconfirmed; rule is PROVISIONAL",
             "  " + ", ".join(f"{n} {k}" for k, n in sorted(tally.items()))]
    for r in rows:
        if r["status"] != "PASS":
            lines.append(f"  {r['status']:12s} {r['turn']}: {r['verdict']}; scheduled {r['scheduled']}, cars {r['cars']}, "
                         f"floor {r['floor']}, exit blocked {r['exit_blocked']}")
            if "signal_group" in r:
                lines.append(f"    inspect the whole signal group: {', '.join(r['signal_group']) or 'no other turn'}")
    lines += alerts
    if any(r["status"] == "FAIL" for r in rows):
        status = "FAIL"
    elif any(r["status"] in ("INSPECT", "INCONCLUSIVE") for r in rows):
        status = "INCONCLUSIVE"
    else:
        status = "PASS"
    return result("blocked turns", status, lines, dict(turns=rows, alerts=alerts))
