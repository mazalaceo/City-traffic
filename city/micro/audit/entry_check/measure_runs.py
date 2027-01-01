"""Small sequential audit runs with durable per-run summaries."""

import argparse
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import xml.etree.ElementTree as ET

from entry_guard import entry_guard

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BIN = Path("/usr/local/lib/python3.13/site-packages/sumo/bin")


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(path.suffix + ".part")
    with part.open("wb") as stream:
        stream.write(gzip.compress(json.dumps(value, sort_keys=True, allow_nan=False).encode(), mtime=0))
        stream.flush()
        os.fsync(stream.fileno())
    part.replace(path)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def memory():
    while True:
        result = subprocess.run(["free", "-m"], capture_output=True, text=True, check=True)
        available = int(next(line for line in result.stdout.splitlines() if line.startswith("Mem:")).split()[-1])
        if available >= 4000:
            return available
        print("VERIFIED waiting for 4000 MB:", available, flush=True)
        time.sleep(30)


def portable(command, data):
    return [str(x).replace(str(data), "$DATA").replace(str(ROOT) + "/", "") for x in command]


def run(job, data):
    name, seed = job["name"], job["seed"]
    folder = HERE / ".work" / "runs" / name / str(seed)
    folder.mkdir(parents=True, exist_ok=True)
    net, routes = ROOT / job["net"], ROOT / job["routes"]
    stamp = dict(job=job, net=digest(net), routes=digest(routes),
                 runner=digest(__file__), guard=digest(HERE / "entry_guard.py"))
    target = HERE / "evidence" / f"{name.replace('/', '_')}_{seed}.json.gz"
    if target.exists():
        with gzip.open(target, "rt") as stream:
            previous = json.load(stream)
        if previous["fingerprint"] != stamp:
            raise ValueError("Stale audit record: " + str(target))
        print("VERIFIED resumed", name, seed, flush=True)
        return previous
    available = memory()
    command = [BIN / "sumo", "-n", net, "-r", routes, "--threads", "1", "--seed", str(seed),
               "--begin", "0", "--end", str(job["end"]), "--no-step-log", "true",
               "--tripinfo-output", folder / "trips.xml", "--tripinfo-output.write-unfinished", "true",
               "--tripinfo-output.write-undeparted", "true", "--log", folder / "sumo.log",
               "--collision-output", folder / "collisions.xml", *job["options"]]
    start = time.monotonic()
    with (folder / "console.txt").open("w") as stream:
        completed = subprocess.run(list(map(str, command)), stdout=stream, stderr=subprocess.STDOUT, timeout=1190)
    if completed.returncode:
        raise RuntimeError(f"SUMO failed {name} {seed}: {(folder / 'console.txt').read_text()[-1600:]}")
    by_edge = entry_guard(folder / "trips.xml", routes, end_s=job["end"])
    lengths = {e.get("id"): [float(l.get("length")) for l in e.findall("lane")]
               for e in ET.parse(net).getroot().findall("edge") if e.get("from")}
    for edge, row in by_edge.items():
        row["lane_lengths_m"] = lengths[edge]
    scheduled = sum(row["scheduled"] for row in by_edge.values())
    entered = sum(row["entered"] for row in by_edge.values())
    wait = sum(row["waiting_to_enter_s"] for row in by_edge.values())
    road = sum(row["delay_on_road_s"] for row in by_edge.values())
    bins = [sum(row["entries_5min"].get(i, 0) for row in by_edge.values())
            for i in range(int((job["end"] + 299) // 300))]
    worst = max(by_edge, key=lambda e: by_edge[e]["max_wait_s"], default=None)
    log = (folder / "sumo.log").read_text()
    row = dict(status="VERIFIED SOFTWARE TEST", fingerprint=stamp, command=portable(command, data),
               available_mb=available, wall_s=round(time.monotonic() - start, 3),
               scheduled=scheduled, entered=entered, never_entered=scheduled-entered,
               waiting_to_enter_s=wait, waiting_mean_per_due_s=wait/scheduled if scheduled else None,
               delay_on_road_s=road, road_mean_per_entered_s=road/entered if entered else None,
               worst_entrance=worst, by_entrance=by_edge, entries_5min=bins,
               lifts=log.count("Teleporting vehicle '"),
               collisions=len(ET.parse(folder / "collisions.xml").getroot().findall("collision")),
               trip_sha256=digest(folder / "trips.xml"), log_sha256=digest(folder / "sumo.log"))
    save(target, row)
    # Only raw outputs made by this function are removed, after the durable record.
    for filename in ("trips.xml", "sumo.log", "collisions.xml", "console.txt"):
        (folder / filename).unlink()
    print("VERIFIED", name, seed, "cars", scheduled, "wait", round(row["waiting_mean_per_due_s"], 3),
          "road", round(row["road_mean_per_entered_s"], 3) if entered else None,
          "never", row["never_entered"], "seconds", row["wall_s"], flush=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("jobs", type=Path)
    args = parser.parse_args()
    (HERE / ".work").mkdir(exist_ok=True)
    with (HERE / ".work/audit.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for job in json.loads(args.jobs.read_text()):
            run(job, args.data)


if __name__ == "__main__":
    main()
