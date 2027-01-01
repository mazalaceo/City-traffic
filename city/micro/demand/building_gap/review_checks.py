"""Light review of retained calculations and only the supplied route/log inputs."""
import argparse
import json
from collections import Counter
from pathlib import Path

from common import HERE, digest, elements, events, require, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    evidence = HERE / "evidence"
    records = [json.loads(p.read_text()) for p in sorted(evidence.glob("morning_*.json"))]
    require(len(records) == 10, "missing route mornings")
    summary = json.loads((evidence / "summary.json").read_text())["families"]
    checked_logs = checked_routes = 0
    totals = {f"{arm}_s{seed}": Counter() for arm in ("N", "D") for seed in (42, 7)}
    for record in records:
        pair = []
        for arm in ("N", "D"):
            family = f"{arm}_s{record['seed_family']}"
            route_name = f"learned/{family}/day_{record['day']:03d}/routes.rou.xml"
            route_path = args.data / route_name
            require(digest(route_path) == record["inputs"][route_name], "source route fingerprint changed")
            cars = {}
            for vehicle in elements(route_path, "vehicle", route_input=True):
                route = vehicle.find("route")
                require(route is not None and len(vehicle) == 1 and set(route.attrib) == {"edges"},
                        "historical route uses unsupported content")
                name = vehicle.attrib["id"]
                require(name not in cars, "duplicate source car")
                cars[name] = vehicle.attrib["depart"]
            require(len(cars) == 26352, "source demand changed")
            pair.append(cars)
            checked_routes += 1
            for run in record["arms"][arm]["runs"]:
                folder = (f"day_{record['day']:03d}" if run["offset"] == 0
                          else f"chance{run['offset']}_{record['day']}")
                name = f"learned/{family}/{folder}/sumo.log"
                path = args.data / name
                require(digest(path) == record["inputs"][name], "source log fingerprint changed")
                lifts = events(path, run["settings"]["end"])
                require(len(lifts) == run["totals"]["lifts"], "source lifts differ")
                require(len({e['car'] for e in lifts}) == run["totals"]["lifted_cars"], "source lifted IDs differ")
                totals[family].update(run["totals"])
                checked_logs += 1
        require(pair[0] == pair[1], "N/D car IDs or departure text differ")
    for family, values in totals.items():
        require(all(abs(value - summary[family][key]) < 0.01 for key, value in values.items()),
                "summary differs from source checkpoints")
    mixtures = [json.loads(p.read_text()) for p in sorted((evidence / "mixtures").glob("N_*.json"))]
    budget = json.loads((evidence / "mixtures/budget.json").read_text())
    for key, measured in (("completed_sumo_s", sum(r["sumo_wall_s"] for r in mixtures)),
                          ("completed_case_wall_s", sum(r["wall_s"] for r in mixtures)),
                          ("max_sumo_wall_s", max(r["sumo_wall_s"] for r in mixtures)),
                          ("min_available_mb", min(r["memory"]["available_mb"] for r in mixtures))):
        require(abs(budget[key] - measured) < 0.001, "resource report differs: " + key)
    findings = {}
    for seed in (42, 7):
        n, d = summary[f"N_s{seed}"], summary[f"D_s{seed}"]
        findings[str(seed)] = dict(lift_ratio=n["lifts"] / d["lifts"],
            lifted_car_run_ratio=n["lifted_cars"] / d["lifted_cars"],
            lower_delay_N=n["delay_lower_mean_s"], lower_delay_D=d["delay_lower_mean_s"])
    result = dict(status="VERIFIED SOFTWARE TEST review", route_files=checked_routes,
                  source_logs=checked_logs, completed_records=len(mixtures), findings=findings,
                  limits="No map rebuild, new simulation, tripinfo reparse or physical power-cut test.")
    save(evidence / "review/audit.json", result)
    print(f"verified: {checked_routes} route schemas/pairs, {checked_logs} log fingerprints/lift counts; "
          f"{len(mixtures)} completed records reconcile with resource report")
    print("verified source summary: " + json.dumps(findings, sort_keys=True))


if __name__ == "__main__":
    main()
