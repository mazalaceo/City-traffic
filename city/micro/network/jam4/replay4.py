"""Run the chosen mornings again from time 0, one after another, recording only this place.

A replay counts only if its lifts equal the saved log exactly. SOFTWARE TEST.
Use: python3 replay4.py   (needs the compiled recorder SCRATCH/probe, see README.md)
"""
import json
import subprocess
import time
from pathlib import Path

from common import DATA, HERE, LIGHT, NET, PLACE, SCRATCH, events, mornings, settings
from replay import command, local_lanes, validate_prefix  # from jams3
from diagnose import checksum


def manifest(morning):
    """The settings the saved morning was run with, read from its own output header."""
    opts = settings(morning["folder"] / "tripinfo.xml")
    route = DATA / "learned" / morning["family"] / f"day_{morning['day']:03}" / "routes.rou.xml"
    return dict(seed=opts["seed"], route=str(route.relative_to(DATA)), source=str(morning["folder"].relative_to(DATA)),
                options={k: v for k, v in opts.items()
                         if not any(word in k for word in ("file", "output", "log"))},
                devices=dict(measure="additional-files" in opts, vehroute="vehroute-output" in opts,
                             tripinfo="tripinfo-output" in opts))


def free_gb():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable"):
            return int(line.split()[1]) / 1024 ** 2


def run(case, morning, lanes):
    folder = SCRATCH / "replays" / case["id"].replace("/", "_")
    folder.mkdir(parents=True, exist_ok=True)
    info = manifest(morning)
    source = events(morning["folder"] / "sumo.log")
    start, stop = case["window"]
    end = stop
    if source and not any(e["time"] < stop for e in source):
        end = source[0]["time"] + 1  # run on until at least one saved lift can be checked
    windows = f"jam4 {start} {stop}\n" + (f"validation {end} {end}\n" if end > stop else "")
    (folder / "windows.txt").write_text(windows)
    (folder / "lanes.txt").write_text("".join(f"lane jam4 {l}\n" for l in lanes) + f"light jam4 {LIGHT}\n")
    args = command(DATA, info, folder) + ["--no-step-log", "true"]
    # need 3 GB to stay free, and one run takes about 2.5 GB (ASSUMED from the other runs here)
    while free_gb() < 5.5:
        time.sleep(60)
    begun = time.monotonic()
    with (folder / "console.txt").open("w") as console:
        done = subprocess.run(["nice", "-n", "10", str(SCRATCH / "probe"), str(folder), *args],
                              stdout=console, stderr=subprocess.STDOUT, timeout=3600)
    # an exit code of 0 is not proof: check that SUMO wrote its banner and a recording exists
    log = (folder / "sumo.log").read_text()
    trace = folder / "trace.jsonl.gz"
    if done.returncode or "Simulation version" not in log or trace.stat().st_size < 10000:
        raise RuntimeError(f"{case['id']}: SUMO did not run properly, see {folder}")
    result = validate_prefix(source, events(folder / "sumo.log"), end)
    keep = dict(id=case["id"], role=case["role"], seed=info["seed"], window=[start, stop], checked_until=end,
                passed=result["passed"], lifts_checked=result["expected"], lifts_repeated=result["actual"],
                first_mismatch=result["first_mismatch"], seconds=round(time.monotonic() - begun),
                net_sha256=checksum(NET), routes_sha256=checksum(DATA / info["route"]),
                trace_sha256=checksum(trace))
    (folder / "validation.json").write_text(json.dumps(keep, indent=1) + "\n")
    print(case["role"], case["id"], "PASS" if keep["passed"] else "FAIL (INVALID)", keep["lifts_repeated"], "/",
          keep["lifts_checked"], "lifts before", end, "s;", keep["seconds"], "s", flush=True)
    return keep


def main():
    cases = json.loads((HERE / "evidence/cases.json").read_text())
    every = {m["id"]: m for m in mornings()}
    lanes = local_lanes(NET, set(PLACE))
    print(len(lanes), "lanes recorded", flush=True)
    results = []
    for case in cases:
        results.append(run(case, every[case["id"]], lanes))
        (HERE / "evidence/replays.json").write_text(json.dumps(results, indent=1) + "\n")
    print("all done:", sum(r["passed"] for r in results), "of", len(results), "valid", flush=True)


if __name__ == "__main__":
    main()
