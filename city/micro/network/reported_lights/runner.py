"""Serial, restartable SOFTWARE TESTS. No demand or behavioural option is tuned."""

import argparse
from collections import Counter
import fcntl
import gzip
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

from common import (APPROACHES, DATA, HERE, NET, PROGRAMS, SUMO_ROOT, TARGET, attrs,
                    blocks, checksum, events, routes, safe_options, settings, write_json)

FAMILIES = ("N_s42", "N_s7", "D_s42", "D_s7")
CASES = ("baseline",) + PROGRAMS


def network_area(net):
    """Record only edges touching a junction centre within 450 m, plus target exits."""
    nodes, edges, local, internal = {}, {}, {}, {}
    # The target centre is VERIFIED in the supplied v25p file.
    centre = (32649.27, 32785.56)
    with gzip.open(net, "rt") as stream:
        edge, keep = None, False
        for line in stream:
            if line.startswith("    <edge "):
                a = attrs(line)
                edge = a["id"]
                keep = "function" not in a
                if keep:
                    edges[edge] = (a["from"], a["to"], [])
                elif edge.startswith(":" + TARGET + "_"):
                    internal[edge] = []
            elif line.startswith("        <lane "):
                a = attrs(line)
                if keep:
                    edges[edge][2].append(a["id"])
                elif edge in internal:
                    internal[edge].append(a["id"])
            elif line.startswith("    <junction "):
                a = attrs(line)
                if not a["id"].startswith(":") and math.hypot(float(a["x"]) - centre[0], float(a["y"]) - centre[1]) <= 450:
                    nodes[a["id"]] = a
    selected = {e: v for e, v in edges.items() if v[0] in nodes or v[1] in nodes}
    # Include internal lanes at every nearby junction, not only the target.
    for tag, text in blocks(net):
        if tag != "edge":
            continue
        a = attrs(text)
        if a.get("function") == "internal":
            node = a["id"][1:].rsplit("_", 1)[0]
            if node in nodes:
                for lane in ET.fromstring(text).findall("lane"):
                    local[lane.get("id")] = "internal" if node == TARGET else "nearby"
    for e, (a, b, lanes) in selected.items():
        for lane in lanes:
            local[lane] = "incoming" if b == TARGET else "outgoing" if a == TARGET else "nearby"
    return dict(lanes=local, edges={e: list(v[:2]) for e, v in selected.items()}, nodes=sorted(nodes),
                cut_edges=sorted(selected))


def memory_check():
    result = subprocess.run(["free", "-m"], capture_output=True, text=True, check=True)
    available = int(next(l for l in result.stdout.splitlines() if l.startswith("Mem:")).split()[-1])
    if available < 4000:
        raise RuntimeError("Less than 4000 MB available; no simulation started")
    # Other owners' processes are never stopped.
    active = []
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            name = (proc / "comm").read_text().strip()
            if name in ("sumo", "sumo-gui", "probe", "isolate", "netconvert"):
                active.append(name)
        except (OSError, ProcessLookupError):
            pass
    if active:
        raise RuntimeError("Another simulation/heavy map process is active; no run started")
    return available


def initialise(data):
    work = HERE / "work"
    work.mkdir(exist_ok=True)
    area_path = work / "area.json"
    source_hash = checksum(data / NET)
    for case in CASES:
        smoke_path = HERE / "evidence" / ("smoke_" + case + ".json")
        if not smoke_path.exists():
            raise ValueError("Missing isolated movement gate: " + case)
        smoke = json.loads(smoke_path.read_text())
        net = data / NET if case == "baseline" else work / (case + ".net.xml.gz")
        if not smoke.get("passed") or smoke["net_sha256"] != checksum(net):
            raise ValueError("Failed/stale isolated movement gate: " + case)
        if case != "baseline":
            proof = json.loads((HERE / "evidence" / (case + "_proof.json")).read_text())
            if not proof.get("byte_proof_passed") or proof["source_sha256"] != source_hash or proof["patched_sha256"] != checksum(net):
                raise ValueError("Failed/stale byte proof: " + case)
    if area_path.exists():
        area = json.loads(area_path.read_text())
        if area["net_sha256"] != source_hash:
            raise ValueError("Network area cache is stale")
    else:
        area = network_area(data / NET)
        area["net_sha256"] = source_hash
        write_json(area_path, area)
    g = json.loads((HERE / "evidence/geometry.json").read_text())
    area["main"] = sorted({(t["from"], t["to"]) for t in g["turns"]
                           if t["from"] in (APPROACHES[0], APPROACHES[2]) and t["dir"] == "s"})
    return area


def demand(path, area):
    cars, cohort, main = {}, set(), Counter()
    for e, edges in routes(path):
        if e.get("id") in cars:
            raise ValueError("Duplicate scheduled car")
        cars[e.get("id")] = float(e.get("depart"))
        for a, b in zip(edges, edges[1:]):
            if a in APPROACHES:
                cohort.add(e.get("id"))
            if [a, b] in [list(p) for p in area["main"]]:
                main[a] += 1
    if not cars:
        raise ValueError("No scheduled cars")
    return cars, cohort, dict(main)


def cut_visits(source, out, area):
    """Open-boundary visits from recorded learned exit times, preserving movement counts."""
    # vehroute exit times establish boundary arrivals; never invent demand times.
    visits, omitted, no_exit = [], 0, 0
    selected = set(area["cut_edges"])
    context = ET.iterparse(source / "vehroute.xml", events=("start", "end"))
    _, root = next(context)
    for event, v in context:
        if event != "end" or v.tag != "vehicle":
            continue
        r = v.find("route")
        if r is None:
            group = v.find("routeDistribution")
            if group is not None:
                r = next((x for x in group if x.get("exitTimes")), None)
        if r is None:
            raise ValueError("Missing learned visited route")
        edges = r.get("edges").split()
        times = r.get("exitTimes", "").split()
        if len(times) > len(edges):
            raise ValueError("Exit times exceed route")
        start = None
        for i in range(len(edges) + 1):
            inside = i < len(edges) and edges[i] in selected
            if inside and start is None:
                start = i
            if not inside and start is not None:
                if i - start >= 2:
                    if start == 0:
                        depart = float(v.get("depart"))
                    elif start - 1 < len(times) and float(times[start - 1]) >= 0:
                        depart = float(times[start - 1])
                    else:
                        no_exit += 1
                        start = None
                        continue
                    visits.append((depart, v.get("id"), start, edges[start:i]))
                else:
                    omitted += 1
                start = None
        root.clear()
    if no_exit:
        # A never-reached boundary is not a learned visit; count explicitly.
        pass
    out.parent.mkdir(parents=True, exist_ok=True)
    r = ET.Element("routes")
    for depart, vid, start, edges in sorted(visits):
        v = ET.SubElement(r, "vehicle", id=f"{vid}_visit_{start}", depart=f"{depart:.2f}",
                          departLane="best", departPos="base", departSpeed="0")
        ET.SubElement(v, "route", edges=" ".join(edges))
    ET.ElementTree(r).write(out, encoding="unicode", xml_declaration=True)
    return dict(visits=len(visits), single_edge_visits=omitted, unreached_boundaries=no_exit,
                status="VERIFIED recorded visits; ASSUMED open boundary, lane and zero entry speed")


def trip_metrics(path, scheduled, cohort, lifts, end):
    lifted = {e["vehicle"] for e in lifts}
    seen, values = set(), {}
    sums = {"city": Counter(), "crossing": Counter()}
    for _, t in ET.iterparse(path):
        if t.tag != "tripinfo":
            continue
        vid = t.get("id")
        if vid not in scheduled or vid in seen:
            raise ValueError("Unknown/duplicate tripinfo car")
        seen.add(vid)
        dep, arr = float(t.get("depart")), float(t.get("arrival"))
        unfinished = arr < 0 or bool(t.get("vaporized", ""))
        elapsed = max(0, end - scheduled[vid])
        lo = elapsed if dep < 0 else float(t.get("timeLoss")) + float(t.get("departDelay"))
        if not 0 <= lo <= elapsed + 0.02:
            raise ValueError("Invalid measured delay")
        censored = unfinished or vid in lifted
        hi = max(lo, elapsed) if censored else lo
        values[vid] = [dep, arr, float(t.get("timeLoss")), float(t.get("departDelay")), t.get("vaporized", "")]
        for group in ("city", "crossing") if vid in cohort else ("city",):
            s = sums[group]
            s.update(cars=1, unfinished=int(unfinished), never_entered=int(dep < 0),
                     lifted=int(vid in lifted), censored=int(censored), lower=lo, upper=hi)
        t.clear()
    if seen != set(scheduled):
        raise ValueError("Missing tripinfo cars")
    for s in sums.values():
        if s["cars"]:
            s["delay_lower_s"] = s["lower"] / s["cars"]
            s["delay_upper_s"] = s["upper"] / s["cars"]
            s["eventual_delay_upper"] = "infinity" if s["censored"] else s["delay_upper_s"]
            s["unfinished_share"] = s["unfinished"] / s["cars"]
            s["lifted_share"] = s["lifted"] / s["cars"]
    digest = __import__("hashlib").sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()
    return {k: dict(v) for k, v in sums.items()}, digest


def classify(lane, area):
    return area["lanes"].get(lane)


def run_one(data, area, family, day, case, scope, state):
    key = f"{scope}_{family}_{day:03}_{case}"
    result_path = HERE / "evidence/runs" / (key + ".json")
    source = data / "learned" / family / f"day_{day:03}"
    route_path = source / "routes.rou.xml"
    opts = settings(source / "tripinfo.xml")
    if scope == "cut":
        route_path = HERE / "work/cuts" / f"{family}_{day:03}.rou.xml"
        if not route_path.exists():
            info = cut_visits(source, route_path, area)
            write_json(route_path.with_suffix(".json"), info)
    net = data / NET if case == "baseline" else HERE / "work" / (case + ".net.xml.gz")
    fingerprint = dict(net=checksum(net), routes=checksum(route_path), options=safe_options(opts),
                       source_tripinfo=checksum(source / "tripinfo.xml"), source_log=checksum(source / "sumo.log"),
                       runner=checksum(Path(__file__)), common=checksum(HERE / "common.py"), probe=checksum(HERE / "probe"),
                       area=checksum(HERE / "work/area.json"), geometry=checksum(HERE / "evidence/geometry.json"))
    if result_path.exists():
        result = json.loads(result_path.read_text())
        if result["fingerprint"] != fingerprint:
            raise ValueError("Stale completed result: " + key)
        if result.get("validation_passed") is False:
            raise ValueError("Failed baseline must be investigated: " + key)
        return result
    scheduled, cohort, main_demand = demand(route_path, area)
    if scope == "city" and len(scheduled) != 26352:
        raise ValueError("City sample must be the unchanged 30 percent: 26352 cars")
    available = memory_check()
    folder = HERE / "work/current"
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    for lane, kind in area["lanes"].items():
        lines.append(f"{kind} {lane} {lane.rsplit('_', 1)[0]}\n")
    lines += [f"main {a} {b}\n" for a, b in area["main"]]
    (folder / "lanes.txt").write_text("".join(lines))
    args = [str(SUMO_ROOT / "bin/sumo"), "-n", os.path.relpath(net), "-r", os.path.relpath(route_path)]
    for k, v in safe_options(opts).items():
        args += ["--" + k, v]
    args += ["--threads", "1", "--log", os.path.relpath(folder / "sumo.log"),
             "--tripinfo-output", os.path.relpath(folder / "tripinfo.xml")]
    if "vehroute-output" in opts:
        args += ["--vehroute-output", os.devnull]
    if "additional-files" in opts:
        tree = ET.parse(source / Path(opts["additional-files"]).name)
        for e in tree.getroot():
            if "file" in e.attrib:
                e.set("file", os.devnull)
        tree.write(folder / "measure.add.xml", encoding="unicode")
        args += ["--additional-files", os.path.relpath(folder / "measure.add.xml")]
    stop = float(opts["end"])
    state["in_progress"] = dict(key=key, started=time.time())
    write_json(HERE / "evidence/state.json", state)
    begun = time.monotonic()
    with (folder / "console.txt").open("w") as console:
        done = subprocess.run([str(HERE / "probe"), str(folder), str(stop), *args],
                              stdout=console, stderr=subprocess.STDOUT, timeout=1190,
                              env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1"))
    elapsed = time.monotonic() - begun
    state["elapsed_s"] += elapsed
    state["in_progress"] = None
    write_json(HERE / "evidence/state.json", state)
    if done.returncode:
        raise RuntimeError("Simulation failed: " + key + "; inspect work/current/console.txt")
    log = (folder / "sumo.log").read_text()
    if f"Simulation ended at time: {stop:.2f}" not in log or "Error:" in log:
        raise ValueError("Incomplete or erroneous SUMO log")
    lifts = events(folder / "sumo.log")
    metrics, trip_digest = trip_metrics(folder / "tripinfo.xml", scheduled, cohort, lifts, stop)
    probe = json.loads((folder / "probe.json").read_text())
    local_lifts = [e for e in lifts if classify(e["lane"], area) in ("incoming", "internal")]
    nearby_lifts = [e for e in lifts if classify(e["lane"], area)]
    for field, categories in (("standing_local", ("incoming", "internal")),
                              ("standing_nearby", ("incoming", "internal", "nearby", "outgoing")),
                              ("standing_internal", ("internal",))):
        ids = set(probe[field])
        for e in lifts:
            if classify(e["lane"], area) in categories and e["reason"] in ("yield", "jam", "wrong lane"):
                ids.add(e["vehicle"])
                probe["standing_by_lane"].setdefault(e["lane"], []).append(e["vehicle"])
        probe[field] = sorted(ids)
    probe["standing_by_lane"] = {l: sorted(set(v)) for l, v in probe["standing_by_lane"].items()}
    # Keep long-wait evidence; zero waits need not fill the evidence allowance.
    probe["max_wait_by_lane"] = {l: w for l, w in probe["max_wait_by_lane"].items() if w >= 100}
    result = dict(status="VERIFIED SOFTWARE TEST", scope=scope, family=family, day=day, case=case,
                  fingerprint=fingerprint, elapsed_s=round(elapsed, 3), available_mb=available,
                  seed=opts["seed"], scheduled=len(scheduled), crossing_cohort=len(cohort), main_demand=main_demand,
                  metrics=metrics, probe=probe, lifts=len(lifts), local_lifts=local_lifts, nearby_lifts=nearby_lifts,
                  lift_event_sha256=__import__("hashlib").sha256(json.dumps(lifts, sort_keys=True).encode()).hexdigest(),
                  trip_outcome_sha256=trip_digest, diagnostic_teleport_setting=opts.get("time-to-teleport", "default"))
    if scope == "city" and case == "baseline":
        original_lifts = events(source / "sumo.log")
        original_metrics, original_digest = trip_metrics(source / "tripinfo.xml", scheduled, cohort, original_lifts, stop)
        result["validation_passed"] = original_lifts == lifts and original_digest == trip_digest
        result["source_lifts"] = len(original_lifts)
        result["source_metrics_equal"] = original_metrics == metrics
    write_json(result_path, result)
    print(key, f"{elapsed:.1f}s", "lifts", len(lifts), "here", len(local_lifts),
          "stand300", len(probe["standing_local"]), "validation", result.get("validation_passed", "n/a"), flush=True)
    # Keep compact completed evidence; only delete outputs made by this runner.
    for name in ("tripinfo.xml", "sumo.log", "console.txt", "probe.json", "measure.add.xml", "lanes.txt"):
        (folder / name).unlink(missing_ok=True)
    if result.get("validation_passed") is False:
        raise ValueError("Baseline does not reproduce source; comparisons blocked")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--budget-seconds", type=float, default=10800)
    ap.add_argument("--scope", choices=("all", "cut", "city"), default="all")
    args = ap.parse_args()
    (HERE / "work").mkdir(exist_ok=True)
    with (HERE / "work/runner.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state_path = HERE / "evidence/state.json"
        state = json.loads(state_path.read_text()) if state_path.exists() else dict(elapsed_s=0, in_progress=None)
        if state.get("in_progress"):
            # Charge an interrupted run at its full maximum; never erase elapsed work.
            state["elapsed_s"] += 1190
            state["in_progress"] = None
            write_json(state_path, state)
        area = initialise(args.data)
        jobs = []
        if args.scope in ("all", "cut"):
            jobs += [(f, d, c, "cut") for f in FAMILIES for d in range(16, 21) for c in CASES]
        if args.scope in ("all", "city"):
            jobs += [(f, d, c, "city") for d in range(16, 21) for f in FAMILIES for c in CASES]
        for family, day, case, scope in jobs:
            key = f"{scope}_{family}_{day:03}_{case}"
            exists = (HERE / "evidence/runs" / (key + ".json")).exists()
            if not exists and state["elapsed_s"] + 1190 > min(10800, args.budget_seconds):
                state["stop_reason"] = "INCOMPLETE: insufficient remaining budget for a bounded run"
                write_json(state_path, state)
                print(state["stop_reason"], "elapsed", round(state["elapsed_s"], 1), flush=True)
                return
            run_one(args.data, area, family, day, case, scope, state)
        state["stop_reason"] = "requested matrix complete"
        write_json(state_path, state)


if __name__ == "__main__":
    main()
