"""Sequential endpoint tests on fixed learned routes, with safe continuation."""
import argparse
import json
import math
import os
import shutil
import subprocess
import time
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from common import HERE, ROOT, LOCAL, MAIN, VERSION, Network, digest, events
from common import require, routes, same_cars, save, settings, trips
from study import totals, write_csv

SUMO = Path("/usr/local/lib/python3.13/site-packages/sumo/bin/sumo")
ARMS = ("starts", "ends", "both")


def trim(car, net, arm):
    path, attrs = car["edges"], dict(car["attrs"])
    first, last = 0, len(path) - 1
    main = [i for i, edge in enumerate(path) if net.edges[edge]["kind"] in MAIN]
    if main:
        if arm in ("starts", "both") and net.edges[path[0]]["kind"] in LOCAL:
            first = main[0]
        if arm in ("ends", "both") and net.edges[path[-1]]["kind"] in LOCAL:
            last = main[-1]
    require(first <= last, "endpoint trims cross")
    if first:
        attrs.update(departPos="0.00", departLane="best")
    if last < len(path) - 1:
        attrs["arrivalPos"] = f'{net.edges[path[last]]["length"]:.2f}'
    return dict(attrs=attrs, edges=path[first:last + 1]), (first > 0, last < len(path) - 1)


def make_routes(source, target, net, arm):
    changes = Counter()
    cars = {}
    with target.open("w") as stream:
        stream.write("<routes>\n")
        for name, car in source.items():
            new, (start, end) = trim(car, net, arm) if arm != "replay" else (car, (False, False))
            cars[name] = new
            changes["starts"] += int(start)
            changes["ends"] += int(end)
            changes["unchanged"] += int(new == car)
            item = ET.Element("vehicle", {"id": name, **new["attrs"]})
            ET.SubElement(item, "route", {"edges": " ".join(new["edges"])})
            stream.write(ET.tostring(item, encoding="unicode") + "\n")
        stream.write("</routes>\n")
    check = routes(target, net)
    same_cars(source, check)
    require(check == cars, "written mixture changed")
    for name, car in check.items():
        old = source[name]
        if arm == "starts":
            require(car["edges"][-1] == old["edges"][-1] and
                    car["attrs"].get("arrivalPos") == old["attrs"].get("arrivalPos"), "changed fixed end")
        if arm == "ends":
            require(car["edges"][0] == old["edges"][0] and
                    all(car["attrs"].get(k) == old["attrs"].get(k)
                        for k in ("departPos", "departLane", "departSpeed")), "changed fixed start")
        require(car["attrs"]["depart"] == old["attrs"]["depart"], "changed departure")
        require(car["attrs"].get("departSpeed") == old["attrs"].get("departSpeed"), "changed start speed policy")
        require(all(car["attrs"].get(k) == old["attrs"].get(k) for k in ("fromTaz", "toTaz", "type", "speedFactor")),
                "changed zone or driver")
    return check, dict(changes)


def resources():
    memory = subprocess.check_output(["free", "-m"], text=True)
    available = int(next(line for line in memory.splitlines() if line.startswith("Mem:")).split()[-1])
    require(available >= 4000, f"only {available} MB available; simulation blocked")
    processes = subprocess.check_output(["ps", "-eo", "pid,comm"], text=True)
    other = [line.strip() for line in processes.splitlines()[1:]
             if line.split()[-1] in ("sumo", "sumo-gui", "duarouter", "netconvert")]
    require(not other, "another visible simulation/heavy SUMO tool is running")
    return dict(free_m=memory.strip(), available_mb=available, other_visible_sumo=other)


def run_one(data, net, source, family, arm, offset, evidence, work, spent):
    preparation_started = time.monotonic()
    source_folder = data / "learned" / family / "day_020"
    source_run = source_folder if offset == 0 else source_folder.parent / f"chance{offset}_20"
    config = settings(source_run / "tripinfo.xml")
    require(config["end"] == 5399 and config["time-to-teleport"] == 300, "unexpected source options")
    name = f"{family}_{arm}_{offset}"
    folder = work / name
    folder.mkdir(parents=True, exist_ok=True)
    cars, changed = make_routes(source, folder / "routes.xml", net, arm)
    inputs = {
        "map": digest(data / "v25p/working.net.xml.gz"), "source_routes": digest(source_folder / "routes.rou.xml"),
        "source_log": digest(source_run / "sumo.log"), "source_tripinfo": digest(source_run / "tripinfo.xml"),
        "mixture_routes": digest(folder / "routes.xml"), "mixtures_code": digest(Path(__file__)),
        "common_code": digest(HERE / "common.py"), "study_code": digest(HERE / "study.py"),
        "plan": digest(HERE / "PLAN.md"), "computing_plan": digest(HERE / "COMPUTING.md"),
        "sumo_binary": digest(SUMO),
    }
    command = [str(SUMO), "-n", str(data / "v25p/working.net.xml.gz"), "-r", "routes.xml",
               "--begin", "0", "--end", str(config["end"]), "--seed", str(config["seed"]),
               "--time-to-teleport", str(config["time-to-teleport"]), "--threads", "1",
               "--no-step-log", "true", "--log", "sumo.log", "--tripinfo-output", "tripinfo.xml",
               "--tripinfo-output.write-unfinished", "true", "--tripinfo-output.write-undeparted", "true"]
    recorded_command = ["SUMO_BIN/sumo", "-n", "DATA/v25p/working.net.xml.gz", *command[3:]]
    target = evidence / f"{name}.json"
    if target.exists():
        old = json.loads(target.read_text())
        require(old["inputs"] == inputs and old["command"] == recorded_command, "mixture resume inputs changed")
        print("resume " + name, flush=True)
        shutil.rmtree(folder)
        spent += time.monotonic() - preparation_started
        save(work / "budget.json", {"spent_s": spent})
        return old, spent
    preparation_s = time.monotonic() - preparation_started
    spent += preparation_s
    timeout_s = min(1190, 10800 - spent - 30)
    require(timeout_s >= 60, "3 h budget leaves less than 60 seconds")
    memory = resources()
    require(sum(p.stat().st_size for p in HERE.rglob("*") if p.is_file()) < 350_000_000,
            "working files too large before simulation")
    print(f"start {name}: available_mb={memory['available_mb']}; cars={len(cars)}; changed={changed}", flush=True)
    started = time.monotonic()
    # Reserve the full timeout before starting, so a power loss cannot erase its cost.
    save(work / "budget.json", {"spent_s": spent + timeout_s + 30})
    env = {**os.environ, **{k: "1" for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS",
                                           "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS")}}
    with (folder / "console.txt").open("w") as output:
        try:
            done = subprocess.run(command, cwd=folder, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            duration = time.monotonic() - started
            save(evidence / f"{name}.failed.json", dict(status="TIMEOUT", wall_s=duration + preparation_s, inputs=inputs,
                                                      command=recorded_command, memory=memory, timeout_s=timeout_s))
            raise
    duration = time.monotonic() - started
    require(done.returncode == 0, f"SUMO failed for {name}; inspect its own console")
    lifts = events(folder / "sumo.log", config["end"])
    trip = trips(folder / "tripinfo.xml", cars, config["end"], lifts)
    outcome = totals(list(cars), trip, Counter(e["car"] for e in lifts))
    baseline_lifts = events(source_run / "sumo.log", config["end"])
    baseline_trip = trips(source_run / "tripinfo.xml", source, config["end"], baseline_lifts)
    baseline = totals(list(source), baseline_trip, Counter(e["car"] for e in baseline_lifts))
    replay_equal = outcome == baseline if arm == "replay" else None
    log = (folder / "sumo.log").read_text()
    warnings = Counter()
    for line in log.splitlines():
        if line.startswith("Warning:"):
            kind = ("collision" if "collision" in line.lower() else "emergency_braking" if "emergency braking" in line
                    else "lift" if "eleport" in line else "other")
            warnings[kind] += 1
    result = dict(status="VERIFIED SOFTWARE TEST", version=VERSION, family=family, arm=arm,
                  offset=offset, settings=config, inputs=inputs, command=recorded_command,
                  memory=memory, timeout_s=timeout_s, sumo_wall_s=round(duration, 3),
                  wall_s=round(time.monotonic() - preparation_started, 3), changed=changed, totals=outcome,
                  baseline=baseline, replay_equal=replay_equal, warnings=dict(warnings),
                  output_sha256={p: digest(folder / p) for p in ("sumo.log", "tripinfo.xml")})
    save(target, result)
    spent += result["wall_s"] - preparation_s
    save(work / "budget.json", {"spent_s": spent})
    print(f"saved {name}: wall_s={duration:.2f}; totals={outcome}; replay_equal={replay_equal}", flush=True)
    shutil.rmtree(folder)
    if arm == "replay":
        require(replay_equal, "unchanged replay differs; comparisons blocked")
    return result, spent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, default=HERE / "evidence/mixtures")
    parser.add_argument("--work", type=Path, default=HERE / ".work")
    parser.add_argument("--analysis-seconds", type=float, required=True)
    args = parser.parse_args()
    require(math.isfinite(args.analysis_seconds) and args.analysis_seconds >= 2100,
            "analysis reservation must be at least 2100 seconds")
    args.evidence.mkdir(parents=True, exist_ok=True)
    args.work.mkdir(parents=True, exist_ok=True)
    existing = list(args.evidence.glob("N_*.json"))
    spent = args.analysis_seconds + sum(json.loads(p.read_text())["wall_s"] for p in existing)
    # An interrupted or timed-out process also consumes the shared-computer budget.
    ledger = args.work / "budget.json"
    if ledger.exists():
        recorded = json.loads(ledger.read_text())["spent_s"]
        require(math.isfinite(recorded) and recorded >= 0, "invalid computing ledger")
        spent = max(spent, recorded)
    else:
        save(ledger, {"spent_s": spent})
    require(math.isfinite(spent) and spent >= 0, "invalid computing ledger")
    needed = [(family, arm, offset) for family in ("N_s42", "N_s7")
              for arm in ARMS for offset in (0, 1000, 2000)] + [("N_s42", "replay", 0)]
    if any(not (args.evidence / f"{f}_{a}_{k}.json").exists() for f, a, k in needed):
        require(10800 - spent - 30 >= 60, "3 h budget leaves less than 60 seconds")
    setup_started = time.monotonic()
    net = Network(args.data / "v25p/working.net.xml.gz")
    spent += time.monotonic() - setup_started
    results = []
    for family in ("N_s42", "N_s7"):
        setup_started = time.monotonic()
        source = routes(args.data / "learned" / family / "day_020/routes.rou.xml", net)
        spent += time.monotonic() - setup_started
        require(len(source) == 26352, "city demand must stay at supplied 30% cohort")
        if family == "N_s42":
            result, spent = run_one(args.data, net, source, family, "replay", 0, args.evidence, args.work, spent)
            require(result["replay_equal"], "replay gate failed")
            results.append(result)
        for offset in (0, 1000, 2000):
            for arm in ARMS:
                result, spent = run_one(args.data, net, source, family, arm, offset, args.evidence, args.work, spent)
                results.append(result)
    rows = [dict(family=r["family"], arm=r["arm"], sumo_seed=r["settings"]["seed"], **r["totals"], wall_s=r["wall_s"])
            for r in results]
    write_csv(args.evidence / "runs.csv", rows)
    print(f"complete: {len(results)} sequential SOFTWARE TEST simulations; heavy_wall_s={spent:.2f}", flush=True)


if __name__ == "__main__":
    main()
