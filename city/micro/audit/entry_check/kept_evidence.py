"""Keep small extracts of published evidence and measure retained tiny trips."""

import csv
import gzip
import json
from pathlib import Path

from entry_guard import entry_guard
from measure_runs import HERE, ROOT, digest, save

MICRO = ROOT / "city/micro"


def main():
    published, inputs = {}, {}
    tables = ("network/junction_repair/results_v25p/seeds.csv",
              "network/junction_repair/results_v25p/trials.csv",
              "network/junction_repair/results_v25p/share.csv",
              "network/junction_repair/results_v25p/median.csv",
              "network/lane_continuity/results/decisions.csv",
              "network/lane_continuity/results/checks.csv",
              "network/mapgap/local.csv", "network/split_crossings/step3.csv",
              "pilot/enebish/results/software-tests.csv")
    for name in tables:
        path = MICRO / name
        with path.open() as stream:
            published[name] = list(csv.DictReader(stream))
        inputs[name] = digest(path)
    name = "network/short_links/evidence/demand_runs.json"
    path = MICRO / name
    published[name] = [{k: r[k] for k in ("site", "morning", "seed", "scheduled", "entered", "not_inserted",
                                         "insertion_wait_300s", "local_standing_300s", "standing_300s")}
                       for r in json.loads(path.read_text())["runs"]]
    inputs[name] = digest(path)
    for name in ("network/lane_counts/evidence/local_tiny.json",):
        path = MICRO / name
        published[name] = json.loads(path.read_text())
        inputs[name] = digest(path)
    for name in ("pilot/enebish/README.md", "network/junction_repair/README.md",
                 "pilot/central_post/README.md", "pilot/ikh_mongol/README.md",
                 "variants/RESULTS.md", "variants/sambuu_left/RESULTS.md",
                 "network/junction_repair/RESULTS_v25p.md", "network/split_crossings/RESULTS.md",
                 "network/jams3/RESULTS.md", "network/short_links/RESULTS.md",
                 "network/mapgap/FINDINGS.md", "network/reported_lights/RESULTS.md",
                 "network/lane_counts/README.md", "network/working_v2/README.md",
                 "learn/README.md", "learn/results_v25p/README.md", "learn/stands/README.md",
                 "DECISIONS.md"):
        inputs[name] = digest(MICRO / name)
    lights = []
    for path in sorted((MICRO / "network/reported_lights/evidence/runs").glob("*.json")):
        r = json.loads(path.read_text())
        lights.append({k: r[k] for k in ("scope", "family", "day", "case", "scheduled", "seed", "metrics", "lifts")})
        inputs[str(path.relative_to(MICRO))] = digest(path)
    published["reported_lights"] = lights
    lane_counts = []
    for path in sorted((MICRO / "network/lane_counts/evidence/local_measured").glob("*.json")):
        r = json.loads(path.read_text())
        lane_counts.append({k: r[k] for k in ("demand", "case", "seed", "scheduled", "entered", "never_entered",
                                              "delay_per_scheduled_s", "collisions")})
        inputs[str(path.relative_to(MICRO))] = digest(path)
    published["lane_counts"] = lane_counts
    tiny = []
    for folder in sorted((MICRO / "compare/evidence/tiny").iterdir()):
        if not folder.is_dir():
            continue
        trip, routes = folder / "tripinfo.xml", folder / "routes.xml"
        data = entry_guard(trip, routes)
        tiny.append(dict(source=str(folder.relative_to(MICRO)), by_entrance=data))
        inputs[str(trip.relative_to(MICRO))] = digest(trip)
        inputs[str(routes.relative_to(MICRO))] = digest(routes)
    published["tiny_components"] = tiny
    save(HERE / "evidence/published.json.gz", dict(status="VERIFIED kept file evidence, not new simulations",
                                                 inputs_sha256=inputs, data=published))
    print("VERIFIED kept evidence:", len(inputs), "fingerprinted files;", len(tiny), "tiny trip splits")


if __name__ == "__main__":
    main()
