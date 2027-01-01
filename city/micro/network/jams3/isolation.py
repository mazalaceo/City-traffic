"""Build and run one-car path diagnostics, sequentially, without changing a map."""

import argparse
import csv
import json
from pathlib import Path
import subprocess
import time

from diagnose import HERE, checksum, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output-dir",type=Path,default=HERE / "evidence/isolation")
    args = parser.parse_args()
    out = args.output_dir.resolve()
    out.mkdir(exist_ok=True)
    paths = json.loads((HERE / "evidence/isolation_paths.json").read_text())
    facts = json.loads((HERE / "evidence/facts.json").read_text())
    jobs, manifest = [], []
    for place, records in paths.items():
        connections = facts["places"][place]["connections"]
        for index, record in enumerate(records):
            edges = record["edges"]
            lanes = {c["fromLane"] for c in connections if (c["from"], c["to"]) == tuple(edges[:2])}
            for lane in sorted(lanes):
                trial = f"{place}_{index}_{lane}"
                jobs.append(f"{place} {trial} {lane} {' '.join(edges)}\n")
                manifest.append(dict(id=trial, place=place, edges=edges, start_lane=lane, visits=record["visits"]))
    (out / "paths.txt").write_text("".join(jobs))
    write_json(out / "manifest.json", manifest)
    started = time.monotonic()
    rows, runs = [], []
    for seed in (42, 7, 1042):
        target = out / f"seed_{seed}"
        target.mkdir(exist_ok=True)
        command = [str((HERE / "isolate").relative_to(Path.cwd())), str(args.data / "v25p/working.net.xml.gz"),
                   str((out / "paths.txt").relative_to(Path.cwd())), str(target.relative_to(Path.cwd())), str(seed)]
        trial_started = time.monotonic()
        with (target / "console.txt").open("w") as console:
            result = subprocess.run(command, stdout=console, stderr=subprocess.STDOUT, timeout=1190)
        if result.returncode:
            raise RuntimeError("Isolation process failed; see its console.txt")
        rows.extend(dict(r, seed=seed) for r in csv.DictReader((target / "paths.csv").open()))
        runs.append(dict(seed=seed, seconds=round(time.monotonic()-trial_started,3), command=command, exit_code=result.returncode))
        print("isolation seed", seed, "complete", flush=True)
    passed = [r for r in rows if r["entered"] == r["finished"] == "1" and r["lifts"] == r["collisions"] == "0"]
    summary = dict(status="VERIFIED SOFTWARE TEST; artificial isolated paths, not city performance",
                   trials=len(rows), passed=len(passed), failures=[r for r in rows if r not in passed],
                   runs=runs, seconds=round(time.monotonic()-started, 3), net_sha256=checksum(args.data / "v25p/working.net.xml.gz"))
    write_json(out / "summary.json", summary)
    print("SOFTWARE TEST isolated paths:", len(passed), "/", len(rows), "passed;", summary["seconds"], "seconds")


if __name__ == "__main__":
    main()
