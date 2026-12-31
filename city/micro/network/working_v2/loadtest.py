"""SOFTWARE TEST of the working map: put a random tenth of the trips on it and see where cars get stuck.

These are NOT traffic results: only a tenth of the trips, quickest empty-road routes, guessed light
plans.  A stuck place points at something to look at on the map.

    python3 loadtest.py --net working.net.xml.gz --routes routes.rou.xml --changes changes.csv --out DIR

A car that has not moved for 300 s is "teleported" (SUMO lifts it past the blockage) and counted.
With --stuck the run also writes car positions every 10 s and the light states, and the check in
checks/stuck.py looks for queues whose front never moves.  Use --teleport -1 then, or the locks are
lifted away before the check can see them.
"""
import argparse
import collections
import csv
import json
import os
import random
import re
import subprocess
import sys

from common import KX, KY, SUMO_HOME
import runfiles
import stuck
import sumolib

SHARE, SEED = 0.1, 42      # a tenth of the trips, drawn at random
TELEPORT = 300             # seconds standing still before SUMO moves the car on
END = 2 * 3600             # trips leave during the first hour; stop after two
SAME_PLACE = 60.0          # metres: teleports this close are one place (ASSUMED)
SHORT = 15.0               # metres: a very short piece of road (ASSUMED)
NEW_WORK = 30.0            # metres: this close to a change of ours (ASSUMED)

TELEPORTED = re.compile(r"Teleporting vehicle '([^']+)'; (waited too long \((\w[\w ]*)\)|.*?)[,;].*?lane='([^']+)'")


def sample(routes, out, share=SHARE, seed=SEED):
    """Copy a random share of the vehicles to `out`; returns how many."""
    with open(routes, encoding="utf-8") as f:
        text = f.read()
    cars = re.findall(r"    <vehicle .*?</vehicle>\n", text, re.S)
    keep = set(random.Random(seed).sample(range(len(cars)), round(share * len(cars))))
    with open(out, "w", encoding="utf-8") as f:
        f.write("<routes>\n" + "".join(c for k, c in enumerate(cars) if k in keep) + "</routes>\n")
    return len(keep)


def run(net, routes, out_dir, end=END, teleport=TELEPORT, record=False, seed=SEED):
    """One SUMO run.  record=True also writes what the stuck-car check needs."""
    log = os.path.join(out_dir, "sumo.log")
    stats = os.path.join(out_dir, "stats.xml")
    if record:
        options = runfiles.sumo_options(out_dir, net, [routes], seed, end, teleport) + ["--device.fcd.period", "10"]
    else:
        options = ["-n", net, "-r", routes, "--time-to-teleport", str(teleport), "--end", str(end),
                   "--seed", str(seed), "--no-step-log", "--log", log]
    subprocess.run([SUMO_HOME + "/bin/sumo"] + options + ["--threads", "1", "--duration-log.statistics",
                    "--statistic-output", stats, "--no-warnings", "false"], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, env=dict(os.environ, SUMO_HOME=SUMO_HOME))
    return log, stats


def read_log(path):
    """(teleports [(vehicle, reason, lane)], number of collision warnings)."""
    jumps, crashes = [], 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if "collision" in line.lower() and "Teleporting" not in line:
                crashes += 1
            m = TELEPORTED.search(line)
            if m:
                jumps.append((m.group(1), m.group(3) or "collision", m.group(4)))
    return jumps, crashes


def junction_of(net, lane):
    """The junction where a car on this lane was waiting: the one ahead (or the one it is inside)."""
    edge = lane.rsplit("_", 1)[0]
    if edge.startswith(":"):
        name = edge[1:].rsplit("_", 1)[0]
        return net.getNode(name) if net.hasNode(name) else None
    return net.getEdge(edge).getToNode() if net.hasEdge(edge) else None


def guess(node, lane, reasons, net, changed):
    """'light', 'map error' or 'unknown', with the reason for the guess."""
    edge = lane.rsplit("_", 1)[0]
    short = not edge.startswith(":") and net.hasEdge(edge) and net.getEdge(edge).getLength() < SHORT
    x, y = node.getCoord()[:2]
    lon, lat = net.convertXY2LonLat(x, y)
    near_change = any(((lon - a) * KX) ** 2 + ((lat - b) * KY) ** 2 <= NEW_WORK ** 2 for a, b in changed)
    if reasons.most_common(1)[0][0] == "wrong lane":
        return "map error", "cars cannot reach the lane their route needs"
    if node.getType().startswith("traffic_light"):
        return "light", "the junction has a light; its plan is ASSUMED"
    if short:
        return "map error", "queue on a very short piece of road"
    if near_change:
        return "map error", "at a place this build changed"
    return "unknown", "no light and nothing changed here"


def worst_places(net, jumps, changed, top=20):
    spots = collections.defaultdict(list)
    for car, reason, lane in jumps:
        node = junction_of(net, lane)
        if node is not None:
            spots[node.getID()].append((car, reason, lane))
    places = []                                            # junctions close together are one place
    for name, items in sorted(spots.items(), key=lambda kv: -len(kv[1])):
        x, y = net.getNode(name).getCoord()[:2]
        for p in places:
            if (p["x"] - x) ** 2 + (p["y"] - y) ** 2 <= SAME_PLACE ** 2:
                p["items"] += items
                break
        else:
            places.append({"x": x, "y": y, "junction": name, "items": list(items)})
    rows = []
    for p in sorted(places, key=lambda p: -len(p["items"]))[:top]:
        node = net.getNode(p["junction"])
        reasons = collections.Counter(r for _, r, _ in p["items"])
        lane = collections.Counter(l for _, _, l in p["items"]).most_common(1)[0][0]
        cause, why = guess(node, lane, reasons, net, changed)
        lon, lat = net.convertXY2LonLat(p["x"], p["y"])
        streets = sorted({e.getName() for e in list(node.getIncoming()) + list(node.getOutgoing()) if e.getName()})
        rows.append({"rank": len(rows) + 1, "cars teleported": len(p["items"]), "lat": round(lat, 5),
                     "lon": round(lon, 5), "streets": " / ".join(streets), "junction": p["junction"],
                     "reasons": ", ".join(f"{k} {v}" for k, v in reasons.most_common()), "cause guess": cause,
                     "why": why})
    return rows, len(places)


def changed_places(path):
    """(lon, lat) of the roads and junction points this build added or changed."""
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [(float(r["lon"]), float(r["lat"])) for r in csv.DictReader(f)
                if r["what"].startswith(("main road", "junction point", "street cut")) and r["lat"]]


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--routes", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--changes")
    ap.add_argument("--share", type=float, default=SHARE)
    ap.add_argument("--end", type=int, default=END)
    ap.add_argument("--teleport", type=int, default=TELEPORT, help="-1: never move a stuck car")
    ap.add_argument("--stuck", action="store_true", help="also run the stuck-car check")
    ap.add_argument("--seed", type=int, default=SEED, help="which random draw of trips and driving")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    cars = os.path.join(args.out, "sample.rou.xml")
    number = sample(args.routes, cars, args.share, args.seed)
    log, stats = run(args.net, cars, args.out, args.end, args.teleport, args.stuck, args.seed)
    jumps, crashes = read_log(log)
    net = sumolib.net.readNet(args.net)
    rows, places = worst_places(net, jumps, changed_places(args.changes))
    with open(os.path.join(args.out, "worst_places.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["rank", "cars teleported", "lat", "lon", "streets", "junction",
                                          "reasons", "cause guess", "why"])
        w.writeheader()
        w.writerows(rows)
    with open(stats, encoding="utf-8") as f:
        text = f.read()
    vehicles = dict(re.findall(r'(\w+)="(\d+)"', re.search(r"<vehicles [^>]*>", text).group(0)))
    summary = {"label": "SOFTWARE TEST of the map, not traffic results", "trips drawn": number,
               "share of all trips": args.share, "seed": args.seed, "simulated seconds": args.end,
               "teleport after s": args.teleport,
               "map": os.path.abspath(args.net),
               "vehicles": {k: int(v) for k, v in vehicles.items()}, "teleports": len(jumps),
               "teleport reasons": dict(collections.Counter(r for _, r, _ in jumps)),
               "cars teleported": len({c for c, _, _ in jumps}), "collision warnings": crashes, "places": places}
    if args.stuck:
        found = stuck.check_stuck(args.out, args.net, [cars])
        summary["stuck check"] = {"result": found["status"], "lines": found["lines"]}
    with open(os.path.join(args.out, "loadtest.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))
    for r in rows:
        print(f"{r['rank']:2d} {r['cars teleported']:3d}  {r['lat']},{r['lon']}  {r['cause guess']:9s} "
              f"{r['reasons']}  {r['streets'][:50]}")


if __name__ == "__main__":
    sys.exit(main())
