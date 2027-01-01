"""The frozen method-1 judge. One observation is a whole learning sequence."""
import argparse
import gzip
import json
import math
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from inference import compare, compare_delay
from measures import teleport_windows, trips, xml_open
from tool import clean, read_options
from city.micro.learn.sequences.common import (MEASURED, POLICY, SEEDS, SIDES,
    atomic, checked, digest, read, resolve, writer)
from city.micro.learn.sequences.make import check_pair, matched, records

COUNTS = ("lifts", "lifted_cars", "not_finished", "never_entered")


def text_file(path):
    with gzip.open(path, "rt") as stream:
        return stream.read()


def morning(folder, side, seed, day, lock):
    """Read every scheduled car; a missing car is an input error."""
    folder = Path(folder)
    routes = folder / "routes.rou.xml.xz"
    info = folder / "tripinfo.xml.gz"
    log = folder / "sumo.log.gz"
    cars, _ = records(routes)
    scheduled, types = records(folder.parent.parent / f"{side}.trips.xml.gz")
    actual, actual_types = records(routes)
    if actual != scheduled or actual_types != types:
        raise ValueError("morning changed cars, departures, trip ends or driver definitions")
    options = read_options(info)
    for key, expected in (("seed", seed * 1000 + day), ("begin", 0),
                          ("end", 5399), ("step-length", 1), ("threads", 1),
                          ("time-to-teleport", 300)):
        if float(options.get(key, "nan")) != expected:
            raise ValueError("SUMO setting differs from lock: " + key)
    if any(options.get(k) != "true" for k in
           ("tripinfo-output.write-unfinished", "tripinfo-output.write-undeparted")):
        raise ValueError("unfinished and undeparted cars must be included")
    if Path(options.get("net-file", "")).resolve() != resolve(lock["inputs"][f"net_{side}"]):
        raise ValueError("SUMO map differs from lock")
    if Path(options.get("route-files", "")).resolve() != routes.with_suffix("").resolve():
        raise ValueError("SUMO did not use the saved morning routes")
    # Only the command hook may add recording flags; no hidden traffic changes.
    command = read(folder / "command.json")
    if command != read(folder / "receipt.json")["command"]:
        raise ValueError("morning command changed")
    flags = command[1::2]
    if len(command) % 2 != 1 or len(flags) != len(set(flags)):
        raise ValueError("malformed or repeated SUMO command option")
    allowed = {"-n", "-r", "-a", "--begin", "--end", "--seed", "--no-step-log",
               "--time-to-teleport", "--tripinfo-output", "--tripinfo-output.write-unfinished",
               "--tripinfo-output.write-undeparted", "--vehroute-output", "--vehroute-output.exit-times",
               "--vehroute-output.write-unfinished", "--log", "--step-length", "--threads"}
    recording = {"--fcd-output", "--fcd-output.attributes", "--precision"}
    if not allowed <= set(flags) or set(flags) - allowed - recording:
        raise ValueError("unexpected simulator option; only the recording hook may add flags")
    rows = trips(info, {c: {"depart": str(r["depart"])} for c, r in cars.items()}, 0, 5399)
    text = text_file(log)
    ended = re.search(r"Simulation ended at time: ([0-9.]+)", text)
    if ended is None or float(ended.group(1).rstrip(".")) != 5399 or "Error:" in text:
        raise ValueError("incomplete or failed SUMO log")
    lifted = re.findall(r"Teleporting vehicle '([^']+)'", text)
    if set(lifted) - cars.keys():
        raise ValueError("unknown lifted car")
    teleport_windows(text, 5399)
    unfinished = {c for c, r in rows.items() if r["arrival"] < 0 or r["removed"]}
    never = {c for c, r in rows.items() if r["depart"] < 0}
    censored = unfinished | set(lifted)
    lower = upper = trip_time = distance = 0.0
    for car, row in rows.items():
        elapsed = 5399 - cars[car]["depart"]
        if car not in never and (row["timeLoss"] < 0 or row["departDelay"] < 0):
            raise ValueError("negative entered-car delay component")
        observed = elapsed if car in never else row["timeLoss"] + row["departDelay"]
        if observed < 0 or observed > elapsed + 1e-6:
            raise ValueError("delay outside its scheduled window")
        lower += observed
        upper += elapsed if car in censored else observed
        trip_time += (row["arrival"] - cars[car]["depart"]
                      if car not in unfinished else elapsed)
    with xml_open(info) as stream:
        for _, item in ET.iterparse(stream):
            if item.tag == "tripinfo":
                value = float(item.attrib["routeLength"])
                if item.get("id") in never and value == -1:
                    value = 0
                if not math.isfinite(value) or value < 0:
                    raise ValueError("invalid trip distance")
                distance += value
                item.clear()
    n = len(cars)
    result = {"status": "VERIFIED", "source": "SUMO output; SOFTWARE TEST",
              "scheduled": n, "lifts": len(lifted), "lifted_cars": len(set(lifted)),
              "not_finished": len(unfinished), "never_entered": len(never),
              "delay_lower": lower / n, "delay_upper": upper / n,
              "trip_time_s": trip_time / n, "trip_time_is_lower_bound": bool(censored),
              "distance_m": distance / n, "distance_is_lower_bound": bool(censored),
              "stand300": None}
    standing = folder / "standing.json"
    if standing.exists():
        ids = read(standing)
        if (not isinstance(ids, list) or len(set(ids)) != len(ids)
                or set(ids) - cars.keys()):
            raise ValueError("invalid standing-car IDs")
        result["stand300"] = len(ids)
    result["shares"] = {k: result[k] / n for k in COUNTS}
    return result


def average(rows):
    """Equal morning weights within each sequence; equal sequence weights overall."""
    keys = ["scheduled", *COUNTS, "delay_lower", "delay_upper", "trip_time_s", "distance_m"]
    out = {k: sum(r[k] for r in rows) / len(rows) for k in keys}
    out["shares"] = {k: sum(r["shares"][k] for r in rows) / len(rows) for k in COUNTS}
    out["stand300"] = (sum(r["stand300"] for r in rows) / len(rows)
                       if all(r["stand300"] is not None for r in rows) else None)
    out["stand300_share"] = (out["stand300"] / out["scheduled"]
                              if out["stand300"] is not None else None)
    for key in ("trip_time_is_lower_bound", "distance_is_lower_bound"):
        out[key] = any(r[key] for r in rows)
    return out


def totals(rows):
    """A car-morning counts once; shared IDs on different mornings count again."""
    n = sum(r["scheduled"] for r in rows)
    out = {"scheduled_car_mornings": n, **{k: sum(r[k] for r in rows) for k in COUNTS}}
    out["shares"] = {k: out[k] / n for k in COUNTS}
    for key in ("delay_lower", "delay_upper", "trip_time_s", "distance_m"):
        out[key] = sum(r[key] * r["scheduled"] for r in rows) / n
    out["distance_total_m"] = sum(r["distance_m"] * r["scheduled"] for r in rows)
    out["stand300"] = (sum(r["stand300"] for r in rows)
                       if all(r["stand300"] is not None for r in rows) else None)
    return out


def analyze(sequences, draws=4000):
    """The outer draw is sequences; the inner draw is their three matched mornings."""
    seeds = [row["seed"] for row in sequences]
    if (any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds)
            or sorted(seeds) != SEEDS):
        raise ValueError("need exactly the declared unique sequence seeds 101 through 120")
    if any(sorted(r["mornings"]) != MEASURED for r in sequences):
        raise ValueError("one observation must hold mornings 10, 11 and 12 together")
    estimates = {}
    for key in ("delay", "lifts", "not_finished"):
        groups = []
        for row in sequences:
            group = []
            for day in MEASURED:
                arms = row["mornings"][day]
                a, b = arms["D"], arms["F"]
                if a["scheduled"] != b["scheduled"]:
                    raise ValueError("unequal scheduled cars")
                group.append((a["delay_lower"], a["delay_upper"], b["delay_lower"], b["delay_upper"])
                             if key == "delay" else (a["shares"][key], b["shares"][key]))
            groups.append(group)
        fn = compare_delay if key == "delay" else compare
        estimates[key] = fn(groups, 1.25, draws=draws, seed=1, alpha=0.0125)
        reports = ((estimates[key]["for_met"], estimates[key]["for_broken"])
                   if key == "delay" else (estimates[key],))
        for report in reports:
            report["sequences"] = report.pop("mornings")
            report["measured_mornings"] = report.pop("runs")
        if key != "delay" and any(sum(b for _, b in g) == 0 for g in groups):
            estimates[key]["note"] = "reference has no events in a sequence: not judged"
    answers = {k: v["answer"] for k, v in estimates.items()}
    answer = ("FAILED" if "BROKEN" in answers.values() else
              "ACCEPTED" if answers["delay"] == "MET" else "INCONCLUSIVE")
    return {"answer": answer, "measures": estimates, "observations": len(sequences),
            "per_measure_alpha": 0.0125}


def checked_receipt(folder, root):
    receipt = read(folder / "receipt.json")
    if receipt["lock_sha256"] != digest(root / "lock.json"):
        raise ValueError("morning used a different lock")
    needed = {"routes.rou.xml.xz", "tripinfo.xml.gz", "sumo.log.gz", "command.json", "outcome.json"}
    if not needed <= receipt["files"].keys():
        raise ValueError("missing recorded output")
    if set(receipt["files"]) - (needed | {"standing.json", "stands.jsonl.gz"}):
        raise ValueError("unexpected recorded output")
    if (folder / "standing.json").exists() != ("standing.json" in receipt["files"]):
        raise ValueError("standing counts must be included in the receipt")
    for name, expected in receipt["files"].items():
        if digest(folder / name) != expected:
            raise ValueError("morning output edited: " + name)
    if receipt["created_ns"] < read(root / "lock.json")["created_ns"]:
        raise ValueError("morning predates lock")
    return receipt


def evaluate(root):
    root = Path(root).resolve()
    lock = checked(root)
    folders = sorted(root.glob("seed_*"))
    if {p.name for p in folders} != {f"seed_{s}" for s in SEEDS} or len(folders) != 20:
        raise ValueError("fewer or more than the declared sequences")
    reference_lock = None
    if lock.get("reference"):
        from city.micro.learn.sequences.reference import validate_reference
        reference_lock = validate_reference(lock["reference"])
        base = Path(reference_lock.get("repository", Path(__file__).resolve().parents[3]))
        reference_lock = {**reference_lock, "inputs": {k: str((base / v).resolve()) for k,v in reference_lock["inputs"].items()}}
    sequences, failed, fingerprints = [], [], {}
    for folder in folders:
        proof = check_pair(folder, lock)
        seed = proof["seed"]
        entry = {"seed": seed, "mornings": {d: {} for d in MEASURED}, "averages": {}, "totals": {}}
        for side in SIDES:
            run = folder / side
            effective_root, effective_lock = root, lock
            if side == "F" and reference_lock is not None:
                copied = read(run / "complete.json")
                for name, expected in copied["files"].items():
                    if digest(run / name) != expected:
                        raise ValueError("imported reference copy changed")
                effective_root = Path(lock["reference"])
                run = effective_root / folder.name / side
                while (run / "import.json").exists():
                    effective_root = Path(read(run / "import.json")["source"])
                    run = effective_root / folder.name / side
                effective_lock = read(effective_root / "lock.json")
                base = Path(effective_lock.get("repository", Path(__file__).resolve().parents[3]))
                effective_lock = {**effective_lock, "inputs": {k: str((base/v).resolve()) for k,v in effective_lock["inputs"].items()}}
            complete, failure = run / "complete.json", run / "failed.json"
            if failure.exists():
                problem = read(failure)
                if (problem["attempts"] != 2 or len(problem["failures"]) != 2 or complete.exists()
                        or problem["lock_sha256"] != digest(root / "lock.json")
                        or not 1 <= problem["day"] <= 12
                        or problem["sim_seed"] != seed * 1000 + problem["day"]):
                    raise ValueError("invalid failed-sequence record")
                failed.append({"seed": seed, "side": side, "problem": problem})
                continue
            if not complete.exists():
                raise ValueError("unfinished sequence; judge only after every pair is terminal")
            done = read(complete)
            if (done["seed"] != seed or done["side"] != side or done["days"] != 12
                    or done["lock_sha256"] != digest(effective_root / "lock.json")):
                raise ValueError("incorrect completed sequence")
            for name, expected in done["files"].items():
                if digest(run / name) != expected:
                    raise ValueError("completed sequence file edited")
            days = [json.loads(line) for line in (run / "days.jsonl").read_text().splitlines()]
            if [r["day"] for r in days] != list(range(1, 13)):
                raise ValueError("sequence must start without memory and contain all 12 mornings")
            for day in MEASURED:
                raw = run / f"day_{day:03d}"
                receipt = checked_receipt(raw, effective_root)
                if (receipt["seed"], receipt["side"], receipt["day"]) != (seed, side, day):
                    raise ValueError("duplicated or mislabelled morning")
                entry["mornings"][day][side] = morning(raw, side, seed, day, effective_lock)
            entry["averages"][side] = average([entry["mornings"][d][side] for d in MEASURED])
            entry["totals"][side] = totals([entry["mornings"][d][side] for d in MEASURED])
        sequences.append(entry)
    # Include manifests, logs and optional diagnostic files in the final identity.
    for folder in folders:
        for path in folder.rglob("*"):
            if path.is_file():
                fingerprints[str(path.relative_to(root))] = digest(path)
    result = {"status": "VERIFIED", "source": "SUMO outputs; SOFTWARE TEST; no exam passed",
              "lock_sha256": digest(root / "lock.json"), "policy": POLICY,
              "maps_tried": lock.get("maps_tried", 1),
              "sequences": sequences, "failed_sequences": failed, "files": fingerprints}
    if failed:
        result.update(answer="INCONCLUSIVE", reason="a sequence failed twice; no replacement or partial decision")
    else:
        result.update(analyze(sequences))
        result["overall"] = {s: average([r["averages"][s] for r in sequences]) for s in SIDES}
        result["totals"] = {s: totals([r["mornings"][d][s] for r in sequences for d in MEASURED])
                            for s in SIDES}
    checked(root)
    return clean(result)


def judge(root):
    root = Path(root)
    with writer(root):
        for arm in (root / ".arms").glob("*"):
            with writer(arm):
                pass
        if (root / "result.json").exists():
            raise ValueError("already judged; a second judgement is refused")
        result = evaluate(root)
        atomic(root / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        print(judge(args.folder)["answer"])
    except (ValueError, KeyError, OSError, ET.ParseError) as error:
        parser.exit(2, f"REFUSED: {error}\n")


if __name__ == "__main__":
    main()
