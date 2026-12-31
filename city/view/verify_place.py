"""Check the shipped Place 1 recordings against a fresh study, one second at a time."""
import argparse
import base64
import gzip
import hashlib
import json
import xml.etree.ElementTree as ET
from bisect import bisect_right
from pathlib import Path

from build import HERE, MICRO, make_page

WINDOW = range(2460, 2940)
SEED = 42


def check(condition, message):
    if not condition:
        raise ValueError(message)


def schedule(path):
    rows = []
    for v in ET.parse(path).findall("vehicle"):
        roads = v.find("route").get("edges").split()
        rows.append([v.get("id"), float(v.get("depart")), roads[0], roads[-1]])
    return sorted(rows)


def verify_lights(net, run, trace):
    # Recover each movement's signal number in the original, separate light strings.
    lights = {light.get("id"): {} for light in net.findall("tlLogic")}
    for state in ET.parse(run / "tls_states.xml").findall("tlsState"):
        t = float(state.get("time"))
        if t in WINDOW:
            lights[state.get("id")][t] = state.get("state")
    check(len(lights) == 2, "expected both junctions")
    links = set()
    offset = 0
    for name, samples in lights.items():
        for c in net.findall(f"connection[@tl='{name}']"):
            links.add((c.get("from") + "_" + c.get("fromLane"), c.get("to") + "_" + c.get("toLane"),
                       c.get("dir"), offset + int(c.get("linkIndex"))))
        offset += len(samples[WINDOW.start])
    check(links == {(c["from"], c["to"], c["dir"], c["i"]) for c in trace["links"]}, "signal link mismatch")
    changes = dict(trace["phases"])
    current = None
    for step, t in enumerate(WINDOW):
        current = changes.get(step, current)
        check(current == "".join(states[t] for states in lights.values()), f"lights at {t}")


def verify_cars(run, trace, trips):
    # Count due and entered cars independently of SUMO's summary.
    due = sorted(row[1] for row in trips)
    entered = sorted(float(v.get("depart")) for v in ET.parse(run / "tripinfo.xml").findall("tripinfo"))
    ends = {name: (start, end) for name, _, start, end in trips}
    expected = [set() for _ in WINDOW]
    clips = {c["id"]: c for c in trace["vehicles"]}
    for name, car in clips.items():
        check(ends[name] == (car["from"], car["to"]), f"endpoints of {name}")
        for step in range(car["start"], car["start"] + len(car["v"])):
            expected[step].add(name)

    lanes = [lane["id"] for lane in trace["lanes"]]
    stopped = {}
    samples = 0
    with gzip.open(run / "fcd.xml.gz") as source:
        for _, frame in ET.iterparse(source):
            if frame.tag != "timestep":
                continue
            t = float(frame.get("time"))
            if t >= WINDOW.stop:
                break
            check(t == samples, f"missing second {samples}")
            samples += 1
            stopped = {v.get("id"): stopped.get(v.get("id"), t) for v in frame
                       if round(float(v.get("speed")) * 10) < 5}
            if t in WINDOW:
                step = int(t) - WINDOW.start
                check({v.get("id") for v in frame} == expected[step], f"cars inside at {t}")
                outside = bisect_right(due, t) - bisect_right(entered, t)
                check(outside == trace["meta"]["waiting_outside"][step], f"outside at {t}")
                for v in frame:
                    name = v.get("id")
                    car = clips[name]
                    k = step - car["start"]
                    if k == 0:
                        check(car["initial_stand_s"] == t - stopped.get(name, t), f"prior stop of {name}")
                    recorded = (car["x"][k], car["y"][k], car["v"][k], car["a"][k], lanes[car["l"][k]])
                    raw = (round(float(v.get("x")) * 10), round(float(v.get("y")) * 10),
                           round(float(v.get("speed")) * 10), round(float(v.get("angle"))) % 360, v.get("lane"))
                    check(recorded == raw, f"position or speed of {name} at {t}")
            frame.clear()
    check(samples == WINDOW.stop, "incomplete positions")


def verify(study, app):
    trips = schedule(study / "scheduled.xml")
    payload = json.dumps([SEED, trips], ensure_ascii=False, separators=(",", ":")).encode()
    digest = hashlib.sha256(payload).hexdigest()
    for i, case in enumerate(json.loads((MICRO / "variants/place.json").read_text()), 4):
        folder = study / case["name"]
        run = folder / str(SEED)
        script = (app / f"recording-{i}.js").read_text()
        trace = make_page.unpack(base64.b64decode(script.split('"')[-2], validate=True))
        check(not make_page.check(trace), "invalid recording")
        meta = trace["meta"]
        check(meta["seed"] == SEED and meta["schedule_sha256"] == digest, "wrong seed or schedule")
        check(schedule(folder / "cars.xml") == trips, "different local trips")
        check((meta["t0"], meta["step_s"], meta["n_steps"]) == (WINDOW.start, 1, len(WINDOW)), "wrong window")
        for key, file in [("net_sha256", "net.xml"), ("trips_sha256", "cars.xml")]:
            check(meta[key] == hashlib.sha256((folder / file).read_bytes()).hexdigest(), f"wrong {file}")
        result = json.loads((folder / "checks.json").read_text())[str(SEED)]
        check(meta["result"] == dict(result["counts"], overlaps=result["pairs"]), "wrong run totals")
        verify_lights(ET.parse(folder / "net.xml"), run, trace)
        verify_cars(run, trace, trips)
        print(folder.name, len(trips), "trips,", len(trace["vehicles"]), "clip IDs,",
              len(WINDOW), "seconds matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("--app", type=Path, default=HERE)
    args = parser.parse_args()
    verify(args.study, args.app)
