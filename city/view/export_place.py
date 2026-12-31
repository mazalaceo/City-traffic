"""Export the fixed middle eight minutes of the variants Place 1 study."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

MICRO = Path(__file__).resolve().parents[1] / "micro"
sys.path.extend(str(MICRO / folder) for folder in ("variants", "pilot"))
import journeys
import pilot_export
from shared import read, require, runfiles

SEED = 42
START, STOP = 2460, 2940
PLACE = "Place 1 · Нарны гүүр x Дунд голын гудамж (МИС)"
WARNING = "UNVALIDATED DIAGNOSTIC SIMULATION - ASSUMED rules - cars still overlap at this junction"


def fingerprint(routes, seed):
    # Include cars outside the clip. A ban can change the middle of the path.
    trips = [[name, float(depart), path[0], path[-1]] for name, (depart, path) in sorted(routes.items())]
    data = json.dumps([seed, trips], separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()


def check_sources(run):
    """Do not stamp one run's schedule on another run's lights or positions."""
    options = runfiles.options_used(run / "summary.xml")
    require(options.get("seed") == str(SEED), "wrong summary seed")
    for name in ("fcd.xml.gz", "tls_states.xml"):
        require(runfiles.options_used(run / name) == options, f"{name} does not match this run")


def drawing(net_path, run):
    net = read(net_path)
    states = {}
    for light in read(run / "tls_states.xml"):
        key = float(light.get("time")), light.get("id")
        require(key not in states, "duplicate light sample")
        states[key] = light.get("state")
    lights = [light.get("id") for light in net.findall("tlLogic")]
    # Join both light strings, moving the second set of link numbers along.
    links = []
    shift = 0
    for light in lights:
        for c in net.findall(f"connection[@tl='{light}']"):
            links.append(dict(i=shift + int(c.get("linkIndex")), dir=c.get("dir"),
                              frm=c.get("from") + "_" + c.get("fromLane"),
                              to=c.get("to") + "_" + c.get("toLane")))
        shift += len(states[START, light])
    phases = []
    for t in range(START, STOP):
        parts = [states.get((t, light)) for light in lights]
        require(all(part and len(part) == len(states[START, light])
                    for light, part in zip(lights, parts)), "missing or incomplete light sample")
        state = "".join(parts)
        if not phases or state != phases[-1][1]:
            phases.append([t - START, state])
    lanes, junctions, crossings, links = pilot_export.geometry(str(net_path), SimpleNamespace(CROSSINGS=[]), links)
    return dict(lanes=lanes, junctions=junctions, crossings=crossings, links=links, phases=phases)


def positions(run, routes, lanes):
    index = {lane["id"]: i for i, lane in enumerate(lanes)}
    summary = runfiles.summary(str(run))
    cars, stopped, waiting = {}, {}, []
    for second, (t, frame) in enumerate(runfiles.positions(str(run), every=1)):
        if t >= STOP:
            break
        require(t == second, "missing position sample before or inside the clip")
        # Carry a continuous stop into the clip only if the earlier samples show it.
        stopped = {name: stopped.get(name, t) for name, p in frame.items() if round(p[3] * 10) < 5}
        if t < START:
            continue
        row = summary[int(t)]
        require(t == START + len(waiting) == row["time"] and len(frame) == row["running"],
                "positions and summary disagree")
        waiting.append(int(row["waiting"]))
        for name, (x, y, angle, speed, lane, _) in frame.items():
            if name not in cars:
                path = routes[name][1]
                cars[name] = {"id": name, "type": "passenger", "length": 5, "width": 1.8,
                              "from": path[0], "to": path[-1], "start": int(t) - START,
                              "initial_stand_s": int(t - stopped.get(name, t)),
                              "x": [], "y": [], "a": [], "v": [], "l": [], "s": []}
            car = cars[name]
            require(car["start"] + len(car["x"]) == t - START, "gap in car recording")
            car["x"].append(round(x * 10))
            car["y"].append(round(y * 10))
            car["a"].append(round(angle) % 360)
            car["v"].append(round(speed * 10))
            car["l"].append(index[lane])
            car["s"].append(0)  # These runs did not record vehicle lamps.
    require(len(waiting) == STOP - START, "incomplete clip")
    return list(cars.values()), waiting


def export(study, out):
    config = json.loads((study / "experiment.json").read_text())
    cases = json.loads((MICRO / "variants/place.json").read_text())
    require(config["cases"] == cases and config["end"] == 5400, "expected the Place 1 experiment")
    schedule = study / "scheduled.xml"
    expected = fingerprint(runfiles.routes(str(schedule)), SEED)
    out.mkdir(parents=True, exist_ok=True)
    for case in cases:
        folder = study / case["name"]
        run = folder / str(SEED)
        journeys.verify(schedule, folder, case)
        route = journeys.check_inputs(folder, SEED, config["end"])
        check_sources(run)
        routes = runfiles.routes(str(route))
        digest = fingerprint(routes, SEED)
        require(digest == expected, "different trips, departures or seed")
        study_checks = json.loads((folder / "checks.json").read_text())
        checks = study_checks[str(SEED)]
        require(checks["accounting"] == "PASS", "accounting failed")
        net = folder / "net.xml"
        trace = drawing(net, run)
        cars, waiting = positions(run, routes, trace["lanes"])
        version = re.search(r"by Eclipse SUMO sumo ([\d.]+)", (run / "summary.xml").read_text()[:300])[1]
        rule = {"permissive": "Left turn gives way", "protected": f"Own arrow · {case.get('seconds')} s",
                "prohibited": "Left turn banned (postponed plan)"}[case["kind"]]
        facts = [
            dict(status="ASSUMED", text=rule + " from road " + case["turn"][0], source="variants/place.json"),
            dict(status="ASSUMED", text="Model trips, fixed local endpoints, 08:00 start and 5 m by 1.8 m cars.",
                 source="variants/examples.py and checks/overlaps.py"),
            dict(status="MAPPED", text="Road layout from OpenStreetMap.", source="bench"),
            dict(status="VERIFIED", text="The frozen bench map has speed errors.", source="AGENTS.md"),
            dict(status="VERIFIED", text=f"SOFTWARE TEST. This rule across all seeds · {study_checks['overall']}. "
                 "The overlap warning covers the junction across rules and seeds. Car lamps were not recorded.",
                 source="variants checks.json and SUMO position file"),
        ]
        meta = dict(title="Place 1 · ASSUMED · " + rule, place=PLACE, lat=47.90171, lon=106.89314,
                    scenario=rule, rule=rule, schedule_sha256=digest, waiting_outside=waiting,
                    focus_junction=config["node"], warning=WARNING, diagnostic=True, run_version="bench",
                    seed=SEED, share=1, step_s=1, t0=START, n_steps=STOP - START, clock_start="08:41",
                    sumo_version=version, net_sha256=pilot_export.sha256(net), trips_sha256=pilot_export.sha256(route),
                    facts=facts, result=dict(checks["counts"], overlaps=checks["pairs"]))
        trace.update(format="ubtrace", version=1, vehicles=cars, meta=meta)
        target = out / (case["name"] + ".json")
        target.write_text(json.dumps(trace, ensure_ascii=False, separators=(",", ":")))
        print(target, len(cars), "cars in clip,", len(routes), "scheduled,", digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    export(args.study, args.out)
