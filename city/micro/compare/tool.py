"""Freeze rules before output exists, collect runs, and compare matched pairs."""
import argparse
import json
import math
import os
import re
from pathlib import Path
import time
from xml.etree import ElementTree as ET

from inference import ALPHA, compare, compare_delay
from measures import METRICS, collect, demand, digest, xml_open


def clean(value):
    if isinstance(value, float) and not math.isfinite(value):
        return "infinity" if value > 0 else "undefined"
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    return value


def write_new(path, value):
    with open(path, "x") as stream:
        json.dump(clean(value), stream, indent=2, allow_nan=False)
        stream.write("\n")


def rules(path):
    value = json.loads(Path(path).read_text())
    if not isinstance(value.get("split_allowance", True), bool):
        raise ValueError("split_allowance must be true or false")
    limits = value["limits"]
    if set(limits) != set(METRICS):
        raise ValueError("owner must supply all four limits")
    for limit in limits.values():
        if (isinstance(limit, bool) or not isinstance(limit, (int, float))
                or not math.isfinite(limit) or limit < 0):
            raise ValueError("owner must supply nonnegative finite limits")
    begin, end, step = (value[k] for k in ("begin", "end", "step"))
    for number in (begin, end, step):
        if (isinstance(number, bool) or not isinstance(number, (int, float))
                or not math.isfinite(number)):
            raise ValueError("invalid observation window")
    if begin < 0 or end <= begin or step <= 0:
        raise ValueError("invalid observation window")
    if not math.isclose((end - begin) / step, round((end - begin) / step)):
        raise ValueError("window must contain whole steps")
    return value


def freeze(rule_path, schedule_path, target):
    spec = rules(rule_path)
    schedule = json.loads(Path(schedule_path).read_text())
    if not isinstance(schedule, list) or not schedule:
        raise ValueError("empty schedule")
    seen, outputs, records = set(), set(), []
    for row in schedule:
        seed = row["seed"]
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2147483647:
            raise ValueError("seed must be a SUMO integer from 0 through 2147483647")
        key = (str(row["morning"]), seed)
        if key in seen:
            raise ValueError("duplicate morning/seed")
        seen.add(key)
        record = {"morning": key[0], "seed": key[1]}
        paired = []
        for side in ("control", "candidate"):
            route = Path(row[side]["routes"]).resolve()
            output = Path(row[side]["output"]).resolve()
            if output.exists() or str(output) in outputs:
                raise ValueError("outputs must be unique and absent before freezing rules")
            outputs.add(str(output))
            cars = demand(route)
            if any(not spec["begin"] <= float(car["depart"]) < spec["end"] for car in cars.values()):
                raise ValueError("departure outside observation window")
            paired.append(cars)
            record[side] = {"routes": os.path.relpath(route), "routes_sha256": digest(route),
                "output": os.path.relpath(output)}
        if paired[0] != paired[1]:
            raise ValueError("unequal cars, departures or vehicle attributes")
        records.append(record)
    # Balance matters: otherwise mornings with more seeds silently get extra weight.
    sizes = {}
    for morning, seed in seen:
        sizes[morning] = sizes.get(morning, 0) + 1
    if len(set(sizes.values())) != 1:
        raise ValueError("schedule must use equal seed counts per morning")
    lock = {"status": "ASSUMED", "source": "owner-supplied limits and pre-run schedule",
            "created_ns": time.time_ns(), "rules_path": os.path.relpath(Path(rule_path).resolve()),
            "rules_sha256": digest(rule_path), "rules": spec, "runs": records}
    write_new(target, lock)
    return lock


def checked_lock(path):
    lock = json.loads(Path(path).read_text())
    if digest(lock["rules_path"]) != lock["rules_sha256"]:
        raise ValueError("rules changed after freeze")
    if rules(lock["rules_path"]) != lock["rules"]:
        raise ValueError("locked rules disagree")
    for row in lock["runs"]:
        for side in ("control", "candidate"):
            part = row[side]
            if digest(part["routes"]) != part["routes_sha256"]:
                raise ValueError("routes changed after freeze")
        if demand(row["control"]["routes"]) != demand(row["candidate"]["routes"]):
            raise ValueError("unequal cars or departures")
    return lock


def read_options(tripinfo):
    with xml_open(tripinfo) as stream:
        text = stream.read(65536).decode("utf-8")
    match = re.search(r'<seed value="([^"]+)"', text)
    if match is None:
        raise ValueError("tripinfo must contain its configuration header with seed")
    header = text.split("-->", 1)[0]
    options = dict(re.findall(r'<([\w.-]+) value="([^"]+)"', header))
    return options


def evaluate(lock_path, draws=4000):
    lock = checked_lock(lock_path)
    spec = lock["rules"]
    alpha = ALPHA if spec.get("split_allowance", True) else 0.05
    rows = []
    for row in lock["runs"]:
        entry = {"morning": row["morning"], "seed": row["seed"]}
        for side in ("control", "candidate"):
            part = row[side]
            folder = Path(part["output"])
            paths = [folder / name for name in ("tripinfo.xml", "fcd.xml.gz", "sumo.log")]
            if any(p.stat().st_mtime_ns < lock["created_ns"] for p in paths):
                raise ValueError("run output predates rule lock")
            options = read_options(paths[0])
            if int(options["seed"]) != row["seed"]:
                raise ValueError("SUMO seed differs from matched schedule")
            actual_routes = options.get("route-files", "").split(",")
            if len(actual_routes) != 1 or Path(actual_routes[0]).resolve() != Path(part["routes"]).resolve():
                raise ValueError("SUMO used different routes than the locked schedule")
            for option, key in (("begin", "begin"), ("end", "end"), ("step-length", "step")):
                if float(options.get(option, "nan")) != spec[key]:
                    raise ValueError("SUMO observation window differs from locked rules")
            include_unfinished = options.get("tripinfo-output.write-unfinished")
            include_undeparted = options.get("tripinfo-output.write-undeparted")
            if include_unfinished != "true" or include_undeparted != "true":
                raise ValueError("tripinfo must include unfinished and undeparted cars")
            if int(options.get("precision", "2")) < 17:
                raise ValueError("FCD speed output needs precision 17")
            trace_options = read_options(paths[1])
            for key in ("seed", "route-files", "begin", "end", "step-length", "precision", "fcd-output"):
                if trace_options.get(key) != options.get(key):
                    raise ValueError("FCD header differs from tripinfo: " + key)
            entry[side] = collect(part["routes"], *paths, spec["begin"], spec["end"], spec["step"])
        rows.append(entry)
    result = {"status": "VERIFIED", "source": "SUMO outputs; SOFTWARE TEST only",
              "rules_sha256": lock["rules_sha256"], "lock_sha256": digest(lock_path),
              "draws": draws, "bootstrap_seed": 1, "runs": rows, "measures": {}}
    result["per_measure_alpha"] = alpha
    mornings = sorted({r["morning"] for r in rows})
    for metric in METRICS:
        groups = [[(r["candidate"]["values"][metric], r["control"]["values"][metric])
                   for r in rows if r["morning"] == morning] for morning in mornings]
        if metric == "delay":
            groups = []
            for morning in mornings:
                group = []
                for row in rows:
                    if row["morning"] == morning:
                        candidate = row["candidate"]
                        control = row["control"]
                        group.append((
                            candidate["delay_lower"], candidate["delay_upper"],
                            control["delay_lower"], control["delay_upper"],
                        ))
                groups.append(group)
            estimate = compare_delay(groups, spec["limits"][metric], draws, alpha=alpha)
        else:
            estimate = compare(groups, spec["limits"][metric], draws, alpha=alpha)
        result["measures"][metric] = estimate
    answers = [r["answer"] for r in result["measures"].values()]
    if "BROKEN" in answers:
        result["answer"] = "BROKEN"
    elif all(answer == "MET" for answer in answers):
        result["answer"] = "MET"
    else:
        result["answer"] = "CANNOT TELL"
    # Refuse a rule file changed while reading the outputs, too.
    checked_lock(lock_path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    before = sub.add_parser("freeze")
    before.add_argument("rules")
    before.add_argument("schedule")
    before.add_argument("lock")
    after = sub.add_parser("compare")
    after.add_argument("lock")
    after.add_argument("result")
    after.add_argument("--draws", type=int, default=4000)
    args = parser.parse_args()
    try:
        if args.command == "freeze":
            freeze(args.rules, args.schedule, args.lock)
            print("rules and matched schedule frozen")
        else:
            result = evaluate(args.lock, args.draws)
            write_new(args.result, result)
            print(result["answer"])
    except (ValueError, KeyError, OSError, ET.ParseError) as error:
        parser.exit(2, f"input error: {error}\n")


if __name__ == "__main__":
    main()
