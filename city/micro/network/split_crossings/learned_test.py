"""Step 4 of PLAN.md: the learned mornings again, on the map with the crossings drawn differently.  SOFTWARE TEST.

DATA=FOLDER python3 learned_test.py NET RUN OUT FIRST LAST      RUN = learning run with day_NNN/routes.rou.xml and tripinfo.xml
"""
import csv
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

import drawings
from cuts import items, require
import median

HERE = Path(__file__).resolve().parent
CRASH = [{"12055261033", "12055261038"}, {"1241686782", "5862390146"}, {"5852504644", "5852504660"}]
CASES = ("same", "joined", "closed")
KNOWN = "6236477546"                     # outline redrawn a little beside the joined pair of place 6 (accepted in PLAN.md)


def usable():
    """Pairs without a light that can be joined; of pairs sharing a junction the one with most planned cars."""
    out, taken = [], set()
    for r in sorted(drawings.chosen(HERE / "pairs.csv"), key=lambda r: -int(r["planned_cars"])):
        pair = {r["junction_a"], r["junction_b"]}
        if pair not in CRASH and not pair & taken:
            out.append(r)
            taken |= pair
    return out


def build(net, out, pairs):
    out.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        target = out / f"{case}.net.xml"
        if not target.exists():
            part = out / f"{case}.part.xml"
            drawings.draw(net, part, pairs, case)
            part.rename(target)
    for case in CASES[1:]:
        diff = drawings.elsewhere(out / "same.net.xml", out / f"{case}.net.xml", pairs, case)
        print(case, len(pairs), "pairs; differences elsewhere:", diff, flush=True)
        ends = {e.get("id"): (e.get("from"), e.get("to")) for e in items(str(out / "same.net.xml")) if e.tag == "edge"}
        near = [d for d in diff if KNOWN in d or (d.startswith("road ") and d.endswith(" changed") and KNOWN in ends[d.split()[1]])]
        require(case == "joined" and len(near) == len(diff) or not diff, "changed something elsewhere")


def settings(run, day):
    """Seed, end and lift time of the finished morning, from the header SUMO writes."""
    head = (run / f"day_{day:03}/tripinfo.xml").open().read(4000)
    pick = lambda key: re.search(rf'<{key} value="([^"]+)"', head).group(1)
    return pick("seed"), pick("end"), pick("time-to-teleport")


def morning(job):
    net, routes, folder, seed, end, lift = job
    if (folder / "done").exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    done = subprocess.run([drawings.SUMO("sumo"), "-n", net, "-r", routes, "--begin", "0", "--end", end, "--seed", seed,
                           "--time-to-teleport", lift, "--no-step-log", "true", "--log", folder / "sumo.log",
                           "--tripinfo-output", folder / "tripinfo.xml", "--tripinfo-output.write-unfinished", "true",
                           "--tripinfo-output.write-undeparted", "true"], capture_output=True, text=True)
    require(done.returncode == 0, done.stderr[-800:])
    (folder / "done").touch()
    print(folder.parent.name, folder.name, "ready", flush=True)


def count(folder, ends, here):
    at = other = 0
    for lane in re.findall(r"Teleporting vehicle '[^']+'.*?lane='([^']+)'", (folder / "sumo.log").read_text()):
        j = lane[1:].rsplit("_", 2)[0] if lane.startswith(":") else ends[lane.rsplit("_", 1)[0]]
        at += j in here
        other += j not in here
    n, minutes, trips = Counter(), 0.0, 0
    for _, t in ET.iterparse(folder / "tripinfo.xml"):
        if t.tag == "tripinfo":
            finished = float(t.get("arrival")) >= 0
            n[finished] += 1
            trips += 1
            minutes += (float(t.get("duration")) + float(t.get("departDelay"))) / 60
            t.clear()
    return dict(lifts_at_crossings=at, lifts_elsewhere=other, finished=n[True], not_finished=n[False], mean_trip_min=round(minutes / trips, 3))


if __name__ == "__main__":
    net, run, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    days = range(int(sys.argv[4]), int(sys.argv[5]) + 1)
    pairs = usable()
    build(net, out / "nets", pairs)
    jobs = [(net, run / f"day_{days[-1]:03}/routes.rou.xml", out / run.name / f"untouched_{days[-1]}", *settings(run, days[-1]))]
    for day in days:
        source = run / f"day_{day:03}/routes.rou.xml"
        for case in CASES:
            folder = out / run.name / f"{case}_{day}"
            folder.mkdir(parents=True, exist_ok=True)
            cars = source
            if case != "same":
                cars = folder / "cars.xml"
                if not (folder / "done").exists():
                    drawings.new_cars(source, out / "nets" / f"{case}.net.xml", pairs, case, cars)
            jobs.append((out / "nets" / f"{case}.net.xml", cars, folder, *settings(run, day)))
    print("mornings to run", len(jobs), flush=True)
    with ProcessPoolExecutor(2) as pool:                         # two simulations at a time
        list(pool.map(morning, jobs))
    here = {r[k] for r in pairs for k in ("junction_a", "junction_b")} | {f"{median.NEW}_{k}" for k in range(len(pairs))}
    ends = {}
    for path in [out / "nets" / f"{c}.net.xml" for c in CASES]:
        for e in items(str(path)):
            if e.tag == "edge" and e.get("to"):
                ends[path.name.split(".")[0], e.get("id")] = e.get("to")
    rows = []
    for _, _, folder, *_ in jobs:
        case, day = folder.name.split("_")
        table = {k[1]: v for k, v in ends.items() if k[0] == ("same" if case == "untouched" else case)}
        rows.append(dict(run=run.name, morning=int(day), map=case, **count(folder, table, here)))
        print(rows[-1], flush=True)
    before = len(re.findall("Teleporting vehicle", (run / f"day_{days[-1]:03}/sumo.log").read_text()))
    require(rows[0]["lifts_at_crossings"] + rows[0]["lifts_elsewhere"] == before, f"the untouched morning does not repeat: {before}")
    with open(out / f"{run.name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    keys = ("lifts_at_crossings", "lifts_elsewhere", "not_finished")
    total = {c: {k: sum(r[k] for r in rows if r["map"] == c) for k in keys} for c in CASES}
    for c in CASES:
        base = total["same"]
        ok = c == "same" or (total[c][keys[0]] <= 0.2 * base[keys[0]] and total[c][keys[1]] <= 1.25 * base[keys[1]] and total[c][keys[2]] <= base[keys[2]])
        print(c, total[c], "" if c == "same" else "MEETS THE RULE" if ok else "FAILS THE RULE")
