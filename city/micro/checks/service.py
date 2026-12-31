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
    in_box = {lane: k for k in links for lane in k["chain"]}                # inside lane -> link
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
        return state.get(k["tl"], "")[k["li"]:k["li"] + 1] or "r"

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

        # which link is each car waiting for (or on)
        now_at = {}
        for v, c in cars.items():
            lane, route = c["lane"], routes.get(v, [])
            if lane.startswith(":"):
                if lane in in_box:
                    now_at[v] = in_box[lane]
                continue
            edge, i = net.lanes[lane]["edge"], cursor.get(v, 0)
            if edge in route[i:]:
                i = cursor[v] = route.index(edge, i)
                if i + 1 < len(route):
                    turn = (edge, route[i + 1])
                    ks = turns.get(turn)
                    if ks:
                        now_at[v] = from_lane.get((turn, lane), ks[0])

        # cars that left their waiting place during the last second
        for v, (k, lane) in before.items():
            if v not in cars or lane not in wait_lanes[id(k)]:
                continue
            new = cars[v]["lane"]
            if new in wait_lanes[id(k)]:
                continue
            gone_on = new in k["chain"] or (not new.startswith(":") and net.lanes[new]["edge"] == k["to"])
            if not gone_on and net.lanes[k["to_lane"]]["length"] < ONE_SECOND:      # already past a short road
                gone_on = (not new.startswith(f":{k['junction']}_") if new.startswith(":")
                           else net.lanes[new]["edge"] != k["frm"])
            if gone_on:
                turn = (k["frm"], k["to"])
                out[turn]["through"] += 1
                last_pass[k["junction"]] = t
                if turn in queued_before:
                    window(turn, t)["cars"] += 1
        before = {v: (k, cars[v]["lane"]) for v, k in now_at.items()}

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
                    heads[(ids[0], "inside")] = now_at[ids[0]]
            line = on_lane.get(k["from_lane"])
            if line and line[0] in now_at and net.lanes[k["from_lane"]]["length"] - cars[line[0]]["pos"] <= AT_LINE:
                heads[(line[0], "line")] = now_at[line[0]]
        episodes = {key: start for key, start in episodes.items() if key in heads}
        for (v, place), k in heads.items():
            if cars[v]["speed"] >= STANDING:
                continue
            turn = (k["frm"], k["to"])
            start = episodes.setdefault((v, place), t)
            out[turn]["max_wait"] = max(out[turn]["max_wait"], t - start)
            if place == "inside" or letter(state, k) in PERMITTED:
                out[turn]["waiting"] += 1
                out[turn]["blocked"] += int(exit_full(k, v))
    for row in out.values():
        row["exit_share"] = row["blocked"] / row["waiting"] if row["waiting"] else 0.0
        row["windows"] = [row["windows"][i] for i in sorted(row["windows"])]
    return out, last_pass, first_t


def _one_run(net, run_dir, route_files, junctions):
    """Everything the rule needs from one run folder."""
    steps = runfiles.summary(run_dir)
    cars = runfiles.routes(route_files)
    driven = runfiles.driven_routes(run_dir)
    if runfiles.options_used(runfiles.find(run_dir, "vehroutes.xml")).get("vehroute-output.write-unfinished") != "true":
        raise Missing("need --vehroute-output.write-unfinished true, or the cars that are stuck are invisible")
    turns = turns_of(net, junctions)
    lights = runfiles.light_states(run_dir) if any(k["tl"] for ks in turns.values() for k in ks) else {}
    seen, last_pass, begin = measure(net, runfiles.frames(run_dir), lights, driven, turns)
    if begin is None:
        raise Missing("the position file is empty")
    end = steps[-1]["time"]          # demand is counted over the part of the run that was recorded
    demand = collections.Counter()
    for v, (depart, edges) in cars.items():
        edges = edges or driven.get(v, [])
        if begin <= depart <= end:
            demand.update(set(zip(edges, edges[1:])))
    jammed = {j for j, t in last_pass.items() if t is None or t < end - JAM_AFTER}
    return dict(seen=seen, demand=demand, jammed=jammed, turns=turns, teleports=int(steps[-1].get("teleports", 0)))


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
        base = []
        if control_dirs:
            base_net = net if control_net is None else Net(control_net)
            base_files = runfiles.per_run(control_routes or route_files, len(control_dirs))
            base = [_one_run(base_net, d, r, junctions) for d, r in zip(control_dirs, base_files)]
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
