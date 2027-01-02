"""Turn the six recordings into small tables. No simulation runs here.

The same measures are taken in the bad and the good windows. SOFTWARE TEST.
Use: python3 look.py
"""
import gzip
import json
from collections import Counter

from common import HERE, PLACE, SCRATCH, events, lane_node, lifts_at, read_edges
from analyse import chain  # from jams3: follows "who is this car waiting for?"

BIG, SMALL = PLACE
SHORT = ("-1326469952", "1326469952", "1057499911")  # roads between two junctions, under 1.5 m
NAME = {BIG: "BIG", SMALL: "SMALL"}
LONG = 100  # ASSUMED: this many seconds without moving is a "long stop"
MIDDLE = 20  # ASSUMED: this many seconds standing inside a junction is worth listing


def load(folder):
    routes, frames = {}, []
    with gzip.open(folder / "trace.jsonl.gz", "rt") as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("kind") == "route":
                routes[row["vehicle"]] = row
            else:
                frames.append(row)
    return routes, frames


def road(lane):
    return lane.rsplit("_", 1)[0]


def inside(lane):
    """BIG or SMALL if the lane is a path inside that junction, else None."""
    for node in PLACE:
        if lane.startswith(":" + node + "_"):
            return NAME[node]


def stops(frames, minimum, wanted):
    """Every unbroken stop of at least `minimum` seconds on a lane that `wanted` accepts."""
    found = {}
    for frame in frames:
        t = frame["time"]
        for vehicle, car in frame["cars"].items():
            if car["wait"] >= minimum and wanted(car["lane"]):
                onset = t - car["wait"]
                stop = found.setdefault((vehicle, onset), dict(vehicle=vehicle, onset=onset, lane=car["lane"], seconds=0))
                stop["seconds"] = max(stop["seconds"], car["wait"])
    return sorted(found.values(), key=lambda s: (s["onset"], s["vehicle"]))


def query_at(frames, vehicle, onset):
    """The first recorded question about this stopped car: what is ahead, and its next light."""
    for frame in frames:
        car = frame["cars"].get(vehicle)
        if car and "leader" in car and abs(frame["time"] - car["wait"] - onset) < .01:
            return dict(time=frame["time"], leader=car["leader"],
                        foes=[[f[0], round(f[1], 1), round(f[2], 1), f[7], f[8]] for f in car["foes"]],
                        next_light=car["tls"][:1], light_state=next(iter(frame["lights"].values())))


def tail_inside(car, routes, vehicle):
    """A car standing on a very short road with its back still inside the junction behind it."""
    return road(car["lane"]) in SHORT and car["speed"] < .1 and car["pos"] < routes[vehicle]["length"]


def slip_crossings(frames, routes):
    """Cars from the slip road driving across SMALL: where did they stop, and who had a tail in the junction?"""
    seen = {}
    for frame in frames:
        cars = frame["cars"]
        # lanes of the northbound short road that have a car standing with its back in SMALL
        tails = sorted(c["lane"][-1] for v, c in cars.items()
                       if road(c["lane"]) == "-1326469952" and tail_inside(c, routes, v))
        for vehicle, car in cars.items():
            if car["lane"].startswith((":1241686844_8_", ":1241686844_9_")):
                row = seen.setdefault(vehicle, dict(vehicle=vehicle, lane=car["lane"], onset=None, position=None,
                                                    tail_lanes=None, seconds=0))
                if car["speed"] < .1:
                    if row["onset"] is None:
                        row.update(onset=frame["time"], position=round(car["pos"], 1), tail_lanes=tails,
                                   cars_on_exit_road=sum(road(c["lane"]) == "108195270" for c in cars.values()))
                    row["seconds"] = max(row["seconds"], car["wait"])
    return list(seen.values())


def tail_share(case, routes, frames, until):
    """Share of the seconds before `until` in which some car had its back in SMALL from the north road."""
    before = [f for f in frames if case["window"][0] <= f["time"] < until]
    hit = sum(any(road(c["lane"]) == "-1326469952" and tail_inside(c, routes, v) for v, c in f["cars"].items())
              for f in before)
    return dict(seconds=len(before), with_tail=hit)


def measure(case, edges):
    folder = SCRATCH / "replays" / case["id"].replace("/", "_")
    check = json.loads((folder / "validation.json").read_text())
    if not check["passed"]:
        return dict(id=case["id"], role=case["role"], valid=False)
    routes, frames = load(folder)
    start, stop = case["window"]
    frames = [f for f in frames if start <= f["time"] <= stop]
    here = lambda lane: lane_node(lane, edges) in PLACE
    long_stops = stops(frames, LONG, here)
    middle = stops(frames, MIDDLE, inside)
    passed, previous = Counter(), {}
    tails, slip_standing, most_waiting = Counter(), 0, 0
    for frame in frames:
        for vehicle, car in frame["cars"].items():
            old = previous.get(vehicle)
            if old and road(old["lane"]) != road(car["lane"]):
                if inside(old["lane"]) and not car["lane"].startswith(":"):
                    passed[inside(old["lane"])] += 1
            if tail_inside(car, routes, vehicle):
                tails[road(car["lane"])] += 1
            if road(car["lane"]) == "108195270" and car["speed"] < .1:
                slip_standing += 1
        most_waiting = max(most_waiting, sum(c["wait"] >= MIDDLE and here(c["lane"]) for c in frame["cars"].values()))
        previous = frame["cars"]
    lifts = [e for e in lifts_at(events(folder / "sumo.log"), edges) if start <= e["time"] < stop]
    first = long_stops[0] if long_stops else None
    if first:
        first = dict(first, query=query_at(frames, first["vehicle"], first["onset"]))
    # who the first lifted car waits for, half way through its wait (direct SUMO queries only)
    links = []
    if lifts:
        options = [f for f in frames if abs(f["time"] - (lifts[0]["time"] - 150)) <= 5
                   and "leader" in f["cars"].get(lifts[0]["vehicle"], {})]
        if options:
            links = [dict(vehicle=c["vehicle"], lane=c.get("lane"), wait=c.get("wait"),
                          waits_for=[[d["vehicle"], d["kind"]] for d in c.get("candidate_dependencies", [])])
                     for c in chain(options[0]["cars"], lifts[0]["vehicle"], routes)]
    return dict(id=case["id"], role=case["role"], valid=True, window=case["window"], paired=case["paired"],
                lifts_in_window=len(lifts), first_lift=lifts[0] if lifts else None,
                long_stops=len(long_stops), long_stops_in_small=[x for x in long_stops if inside(x["lane"]) == "SMALL"], long_stop_lanes=dict(Counter(s["lane"] for s in long_stops)),
                first_long_stop=first, first_long_stops=long_stops[:8],
                middle_stops={name: dict(count=sum(inside(s["lane"]) == name for s in middle),
                                         longest=max([s["seconds"] for s in middle if inside(s["lane"]) == name], default=0))
                              for name in ("BIG", "SMALL")},
                first_middle_stops=middle[:8],
                tail_car_seconds=dict(tails), slip_road_standing_car_seconds=slip_standing,
                slip_crossings=slip_crossings(frames, routes), most_cars_waiting=most_waiting,
                left_junction=dict(passed), lifted_car_chain=links[:8])


def main():
    edges = read_edges()
    cases = json.loads((HERE / "evidence/cases.json").read_text())
    results = [measure(c, edges) for c in cases]
    # compare tails over the same seconds: up to the bad morning's first 100 s stop inside SMALL
    until = {r["id"]: min(s["onset"] for s in r["long_stops_in_small"]) for r in results
             if r["valid"] and r["role"] == "bad"}
    for case, r in zip(cases, results):
        if r["valid"]:
            routes, frames = load(SCRATCH / "replays" / case["id"].replace("/", "_"))
            r["tail_before_jam"] = tail_share(case, routes, frames, until[case["paired"]])
            r["tail_before_jam"]["until"] = until[case["paired"]]
    (HERE / "evidence/windows.json").write_text(json.dumps(results, indent=1) + "\n")
    for r in results:
        print("==", r["role"], r["id"], "valid" if r["valid"] else "INVALID")
        if r["valid"]:
            for key in ("window", "lifts_in_window", "long_stops", "middle_stops", "tail_car_seconds",
                        "slip_road_standing_car_seconds", "most_cars_waiting", "left_junction"):
                print("  ", key, r[key])
            print("   tail before jam", r["tail_before_jam"])
            for row in r["slip_crossings"]:
                print("   slip car", row)
            print("   first long", r["first_long_stop"])
            print("   first middle", [(s["vehicle"], s["onset"], s["lane"].replace("cluster_1270396026_2513512815", "BIG"),
                                       s["seconds"]) for s in r["first_middle_stops"][:6]])


if __name__ == "__main__":
    main()
