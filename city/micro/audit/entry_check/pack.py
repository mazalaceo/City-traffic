"""Keep small evidence; retain restart checkpoints in audit-owned scratch."""

import os
import sys

from measure_runs import HERE
from entry_summary import collect


def flush_directory(path):
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def main():
    checkpoints = HERE / ".work/checkpoints"
    evidence = HERE / "evidence"
    checkpoints.mkdir(parents=True, exist_ok=True)
    flush_directory(checkpoints.parent)
    if "--restore" in sys.argv:
        for path in checkpoints.glob("*.json.gz"):
            target = evidence / path.name
            if target.exists():
                if target.read_bytes() != path.read_bytes():
                    raise ValueError("Different checkpoint at " + str(target))
            else:
                part = target.with_suffix(".gz.part")
                with part.open("wb") as stream:
                    stream.write(path.read_bytes())
                    stream.flush()
                    os.fsync(stream.fileno())
                part.replace(target)
                flush_directory(evidence)
        print("VERIFIED restored completed checkpoints; repeat batch to resume")
        return
    collect()
    count = 0
    for path in evidence.glob("*.json.gz"):
        if path.name in ("runs.json.gz", "exposure.json.gz", "published.json.gz", "entrances.json.gz", "verification.json.gz"):
            continue
        target = checkpoints / path.name
        if target.exists() and target.read_bytes() != path.read_bytes():
            raise ValueError("Different saved checkpoint")
        path.replace(target)
        flush_directory(checkpoints)
        flush_directory(evidence)
        count += 1
    size = sum(path.stat().st_size for path in evidence.iterdir() if path.is_file())
    print("VERIFIED packed", count, "run checkpoints; evidence bytes", size)
    if size >= 500_000:
        raise ValueError("Evidence exceeds the brief's 500 kB limit")


if __name__ == "__main__":
    main()
