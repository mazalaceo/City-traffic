"""Measure from saved outputs and compare seed ranges without ranking cases."""
import csv
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

import journeys
from shared import checks, read, require, runfiles


def load(path):
    return json.loads(path.read_text())


def still_inside(d, end, driving):
    # Decode the first and last samples, including runs with subsecond steps.
    used = runfiles.options_used(d / "summary.xml")
    step = float(used.get("step-length", 1))
    last = end - step
    t, cars = list(runfiles.positions(d, every=max(step, last)))[-1]
    require(abs(t - last) < 1e-6, "missing final frame")
    require(set(cars) == driving, "last frame and unfinished trips disagree")
    return {name for name, position in cars.items() if position[4].startswith(":")}


def crossings(v, inside):
    route = v.find("route")
    roads = route.get("edges").split()
    exited = sum(float(t) >= 0 for t in route.attrib["exitTimes"].split())
    if v.get("id") in inside:
        require(exited > 0, "missing approach exit")
        exited -= 1
    return list(zip(roads[:exited], roads[1:]))


def measure(folder, seed, end, arms, turns, drivers):
    d = folder / str(seed)
    saved = load(folder / "checks.json")
    status = saved[str(seed)]
    counts = status["counts"]
    routes = journeys.check_inputs(folder, seed, end)
    cars = runfiles.routes(str(routes))
    actual = checks.check_accounting(str(d), [str(routes)])
    require(actual["status"] == status["accounting"] and actual["data"] == counts,
            "accounting changed since the run")
    trips = {}
    for t in runfiles.rows(d / "tripinfo.xml", "tripinfo"):
        name = t.attrib["id"]
        require(name in cars and name not in trips, "unknown or duplicate trip record")
        trips[name] = t
    require(len(trips) == counts["entered"] and len(cars) - len(trips) == counts["waiting_outside"],
            "missing trip record")
    waiting, total = 0, 0
    for name, (due, _) in cars.items():
        t = trips.get(name)
        arrival = float(t.get("arrival")) if t is not None else -1
        total += (arrival if arrival >= 0 else end) - due
        waiting += end - due if t is None else float(t.get("depart")) - due + float(t.get("waitingTime"))

    through = Counter()
    driving = {name for name, t in trips.items() if float(t.get("arrival")) < 0}
    inside = still_inside(d, end, driving) if driving else set()
    seen = set()
    for v in runfiles.rows(d / "vehroutes.xml", "vehicle"):
        name = v.attrib["id"]
        require(name in trips and name not in seen, "unknown or duplicate vehicle route")
        seen.add(name)
        t = trips[name]
        require(journeys.path(v) == cars[name][1], "SUMO changed a route")
        require(v.get("depart") == t.get("depart"), "inconsistent departure records")
        driver = t.get("vType"), v.get("speedFactor", t.get("speedFactor"))
        require(drivers.setdefault((seed, name), driver) == driver, "different driver for " + name)
        through.update(crossings(v, inside))
    require(seen == trips.keys(), "missing vehicle route")
    locks = {status["stuck cars"], status["gridlock"]}
    locked = 1 if "FAIL" in locks else 0 if locks == {"PASS"} else None
    metrics = {f"through {a}": sum(n for (start, _), n in through.items() if a == start) for a in arms}
    metrics.update({f"turn {a} to {b}": through[a, b] for a, b in turns})
    metrics.update(wait_s=waiting, outside=counts.get("waiting_outside"), mean_s=total / len(cars), locked=locked)
    row = dict(seed=seed, entered=counts.get("entered"), finished=counts.get("finished"),
               driving=counts.get("driving"), pairs=status["pairs"], **metrics)
    row.update({k: val for k, val in status.items() if isinstance(val, str)})
    row.update(saved["all"])
    valid = (status["accounting"] == "PASS" and counts["scheduled"] == len(cars)
             and not counts["removed"] and not counts["teleports"])
    return row, valid


def span(values):
    known = [v for v in values if v is not None]
    if not known:
        return "unknown"
    def show(v):
        return str(round(v, 2)) if isinstance(v, float) else str(v)
    lo, hi = min(known), max(known)
    text = show(lo) if hi == lo else f"{show(lo)} to {show(hi)}"
    return text if len(known) == len(values) else text + " (partial)"


def verdict(groups, valid=True):
    if not valid or len(groups) < 2 or any(len(g) != 3 or None in g for g in groups):
        return "CANNOT TELL"
    if len({v for g in groups for v in g}) == 1:
        return "ROBUST"
    if max(min(g) for g in groups) > min(max(g) for g in groups):
        return "SENSITIVE"
    return "CANNOT TELL"


def report(out):
    config = load(out / "experiment.json")
    node = config["node"]
    cases = config["cases"]
    arms = sorted(e.get("id") for e in read(out / "base.xml").findall("edge") if e.get("to") == node)
    turns = sorted({tuple(c["turn"]) for c in cases if "turn" in c})
    original = runfiles.routes(str(out / "scheduled.xml"))
    count = len(original)
    rows, notes, drivers = [], [], {}
    valid = True
    for case in cases:
        name = case["name"]
        folder = out / name
        journeys.verify(out / "scheduled.xml", folder, case)
        lost = len(read(folder / "no-route.xml").findall("vehicle"))
        changed = sum(journeys.path(car) != original[car.get("id")][1]
                      for car in read(folder / "cars.xml").findall("vehicle"))
        valid &= lost == 0
        overall = "NO RUN"
        for seed in checks.SEEDS:
            data = {}
            if lost < count:
                data, ok = measure(folder, seed, config["end"], arms, turns, drivers)
                valid &= ok
                overall = load(folder / "checks.json")["overall"]
                if lost and overall == "PASS":
                    overall = "INCONCLUSIVE"
            rows.append(dict(variant=name, scheduled=count, rerouted=changed, no_route=lost, **data, overall=overall))
        changes = load(folder / "changes.json")
        notes += [f"### {name} · {overall}", "", f"ASSUMED `{json.dumps(case)}`", "",
                  f"Of {count} scheduled cars, {changed} rerouted and {lost} had no route. [IDs]({name}/no-route.xml).",
                  f"[Exact net changes]({name}/net.diff) and [light plan]({name}/lights.xml).",
                  f"[Checks and alerts]({name}/checks.txt)." if lost < count else "Nobody could travel.",
                  "", "~~~", json.dumps(changes, indent=2) if changes else "No net changes.", "~~~", ""]
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with open(out / "table.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, keys)
        writer.writeheader()
        writer.writerows(rows)
    names = [c["name"] for c in cases]
    metrics = [f"through {a}" for a in arms] + [f"turn {a} to {b}" for a, b in turns]
    metrics += ["wait_s", "outside", "mean_s", "locked"]
    header = ["Measurement", *names, "Case means", "All runs", "Conclusion"]
    lines = ["# SOFTWARE TEST at " + node, "", "ASSUMED throughout. No street evidence or exam pass.",
             f"Through second {config['end']} (exclusive). Seeds 42, 43 and 44. [All runs](table.csv).",
             "Through counts completed crossings from each approach. Wait is total stopped seconds plus",
             "delay getting in. Outside counts cars still waiting to enter. Mean seconds run from scheduled",
             "departure to arrival or the end, including cars outside. Locked means a stuck front or a ring",
             "(1 yes, 0 no). No-route cars have no measured time and prevent conclusions.", "",
             "Each case shows its seed range. Separate ranges in any pair mean SENSITIVE. Exact agreement",
             "everywhere means ROBUST. Otherwise CANNOT TELL. These labels describe the recorded software",
             "outputs only. A failed or inconclusive check prevents a clean comparison.", "",
             " | ".join(header), " | ".join(["---"] * len(header))]
    for metric in metrics:
        groups = [[r.get(metric) for r in rows if r["variant"] == name] for name in names]
        means = [statistics.mean(g) if None not in g else None for g in groups]
        lines.append(" | ".join([metric, *map(span, groups), span(means), span(sum(groups, [])),
                                 verdict(groups, valid)]))
    lines.extend(["", "## Changes from the input net and check results", "", *notes])
    (out / "report.md").write_text("\n".join(lines))
    print(out / "report.md", flush=True)


if __name__ == "__main__":
    report(Path(sys.argv[1]))
