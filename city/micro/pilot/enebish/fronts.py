"""Re-read the first locked fronts. A path across a car suggests a wait, it cannot prove one."""
import collections
import json
import sys
from pathlib import Path

import study
from study import C, checks, runfiles, summary
import stuck


def stops(folder, ids):
    """Track each head on its last lane. Keep the first stop and the final continuous one."""
    entered, first, held = {}, {}, {}
    for t, cars in runfiles.positions(folder):
        for v in ids:
            if v not in cars:
                continue
            lane = cars[v][4]
            if v not in entered or entered[v][0] != lane:
                entered[v] = lane, t
                first.pop(v, None)
                held.pop(v, None)
            if cars[v][3] < stuck.STANDING:
                first.setdefault(v, {})
                held.setdefault(v, {})
            else:
                held.pop(v, None)
            for book in (first, held):
                if v in book:
                    frames = book[v]
                    if not frames or t - next(iter(frames)) in (0.5, 1, 2, 10, 30, 60, 90, 135, 180, 210, 270):
                        frames[t] = cars
    return first, held, t, cars


def nearby(cars, v):
    """Include moving traffic. A near car need not be blocking."""
    c = cars[v]
    return {u: [other["lane"], other["pos"], other["speed"]]
            for u, other in cars.items() if u != v and
            (c["x"] - other["x"])**2 + (c["y"] - other["y"])**2 < 15**2}


def snapshot(road, routes, lights, t, positions, start):
    """Use the check's own path and lane-change tests on this frame."""
    cars = {v: dict(x=x, y=y, angle=a, speed=s, lane=l, pos=p)
            for v, (x, y, a, s, l, p) in positions.items()}
    on_lane = collections.defaultdict(list)
    standing = collections.defaultdict(list)
    for v, c in cars.items():
        on_lane[c["lane"]].append(v)
        if c["speed"] < stuck.STANDING:
            standing[c["lane"]].append(v)
    path = []
    v = start
    while v and len(path) < 12:
        if v in [item["car"] for item in path]:
            break
        c = cars[v]
        lane = c["lane"]
        route, exits, _ = routes[v]
        i = sum(0 <= x <= t for x in exits) - int(lane.startswith(":"))
        i = runfiles.route_index(route, max(i, 0), lane, road.inside)
        link = road.link_of(lane, route, i)
        signal = lights[t][link["tl"]][link["li"]] if link and link["tl"] else "-"
        u, change = road.waits_for(v, cars, standing, route, i)
        why = road.reason(v, cars, route, i, u, lights[t], on_lane)
        if change:
            why = "lane change"
        elif u:
            why = "same lane" if lane == cars[u]["lane"] else "path or exit"
        elif why.startswith("unknown"):
            u = road.full_exit(v, cars, on_lane, route, i)
            if u:
                why = "full exit"
        path.append(dict(car=v, lane=lane, pos=c["pos"], signal=signal, next=route[i+1:i+2],
                         reason=why, blocker=u, wanted=sorted(road.wrong_lane(lane, route, i))))
        if v == start or not u:
            path[-1]["near"] = nearby(cars, v)
        path[-1]["speed"] = c["speed"]
        v = u
    return path


def explain(d, seed, record):
    folder = d / str(seed)
    ids = {v for g in record["fronts"] for v in g["cars"]}
    ids.update(v for ring in record["rings"] for v in ring["members"])
    first, held, last, cars = stops(folder, ids)
    road = stuck.Road(checks.Net(str(d / "net.xml")), lambda _: (float(C.CAR["length"]), float(C.CAR["width"])))
    routes, lights = stuck.driven(folder), runfiles.light_states(folder)
    since = {v: next(iter(frames)) for v, frames in held.items()}
    initial = {v: next(iter(frames)) for v, frames in first.items()}
    result = dict(first=initial, fronts=record["fronts"], rings=record["rings"], since=since, frames={})
    for v in sorted(first, key=lambda x: (initial[x], x)):
        frames = first[v] | held.get(v, {}) | {last: cars}
        result["frames"][v] = {t: snapshot(road, routes, lights, t, positions, v)
                               for t, positions in frames.items()}
    return result


def text_path(path):
    def point(p):
        lane = p["lane"]
        for k, node in C.LIGHTS.items():
            lane = lane.replace(":" + node, k)
        return f'{p["car"]} {lane}@{p["pos"]} {p["signal"]} {p["reason"]}'
    return " > ".join(map(point, path)) + " > " + str(path[-1]["blocker"])


def trace(out, cases):
    for pct in study.LOADS:
        for case in cases:
            d = out / str(pct) / case
            records = summary.load(d / "checks.json")
            for seed in checks.SEEDS:
                record = records[str(seed)]
                if "FAIL" not in (record["stuck cars"], record["gridlock"]):
                    continue
                found = explain(d, seed, record)
                (d / str(seed) / "fronts.json").write_text(json.dumps(found, indent=1))
                print(d, seed, found["first"], found["since"], flush=True)
                for v, frames in list(found["frames"].items())[:1]:
                    for t, path in frames.items():
                        print(t, text_path(path), flush=True)


if __name__ == "__main__":
    trace(Path(sys.argv[1]), sys.argv[2:] or study.CASES)
