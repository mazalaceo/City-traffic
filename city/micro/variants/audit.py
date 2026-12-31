"""Rebuild inputs in a temporary directory and check the saved SUMO evidence."""
import argparse
import hashlib
import tempfile
from pathlib import Path

import journeys
import plans
from shared import checks, read, require
from summary import load


def audit(out, routing_net=None):
    config = load(out / "experiment.json")
    if "routing_sha256" in config:
        require(routing_net, "supply the original --routing-net")
        with open(routing_net, "rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == config["routing_sha256"],
                    "wrong routing net")
    else:
        routing_net = None
    schedule = out / "scheduled.xml"
    source = read(schedule)
    for case in config["cases"]:
        folder = out / case["name"]
        journeys.verify(schedule, folder, case)
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Path(tmp)
            plans.make(out / "base.xml", config["node"], case, fresh)
            journeys.assign(source, fresh, case, routing_net)
            for name in ("net.xml", "lights.xml", "net.diff", "changes.json", "cars.xml", "no-route.xml"):
                require((folder / name).read_bytes() == (fresh / name).read_bytes(), f"changed {name}")
        routed = read(folder / "cars.xml").findall("vehicle")
        missing = read(folder / "no-route.xml").findall("vehicle")
        saved = load(folder / "checks.json") if routed else {}
        seeds = checks.SEEDS if routed else ()
        for seed in seeds:
            routes = journeys.check_inputs(folder, seed, config["end"])
            result = checks.check_accounting(str(folder / str(seed)), [str(routes)])
            counts = result["data"]
            require(result["status"] == saved[str(seed)]["accounting"] == "PASS"
                    and counts == saved[str(seed)]["counts"] and counts["scheduled"] == len(routed)
                    and not counts["removed"] and not counts["teleports"], "accounting failed")
        print(folder, len(routed), "routed,", len(missing), "no route,", len(seeds), "seeds matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", type=Path, nargs="+")
    parser.add_argument("--routing-net", type=Path)
    args = parser.parse_args()
    for directory in args.directories:
        audit(directory, args.routing_net)
