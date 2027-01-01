"""Prepare and measure each independent study serially; keep failures visible."""

import json
import os
from pathlib import Path
import subprocess
import sys

from measure_runs import HERE, ROOT, digest, save


def main():
    data = Path(sys.argv[1]).resolve()
    kinds = sys.argv[2:] or ["pilot", "lane_counts", "short_links", "sambuu", "mapgap", "repair",
                             "repair_shares", "split_road", "enebish", "variants", "reported_lights",
                             "stands", "lane_continuity"]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1",
               PYTHONPATH="/opt/pylib", NUMBA_CACHE_DIR=str(HERE / ".work/numba"),
               PATH="/usr/local/lib/python3.13/site-packages/sumo/bin:" + os.environ["PATH"])
    (HERE / ".work").mkdir(exist_ok=True)
    records = []
    for kind in kinds:
        jobs = HERE / ".work" / f"{kind}.json"
        logfile = HERE / ".work" / f"{kind}.log"
        with logfile.open("a") as log:
            if not jobs.exists():
                command = [sys.executable, "-B", str(HERE / "prepare_cases.py"), kind, str(data)]
                result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=1190)
                if result.returncode:
                    print("VERIFIED preparation FAILED", kind, logfile.read_text()[-1500:], flush=True)
                    records.append(dict(kind=kind, stage="prepare", returncode=result.returncode))
                    save(HERE / ".work/batch_status.json.gz", records)
                    continue
            reader = "measure_reported.py" if kind == "reported_lights" else "measure_runs.py"
            for job in json.loads(jobs.read_text()):
                for path, expected in job.get("additional_sha256", {}).items():
                    if digest(ROOT / path) != expected:
                        raise ValueError("Additional input changed: " + path)
            command = [sys.executable, "-B", str(HERE / reader), str(data), str(jobs)]
            print("VERIFIED measuring", kind, len(json.loads(jobs.read_text())), "runs", flush=True)
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
            records.append(dict(kind=kind, stage="measure", returncode=result.returncode))
            print("VERIFIED study", kind, "returncode", result.returncode, logfile.read_text()[-700:], flush=True)
            save(HERE / ".work/batch_status.json.gz", records)
    if any(row["returncode"] for row in records):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
