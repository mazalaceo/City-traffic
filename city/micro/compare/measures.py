"""Read complete SUMO files without retaining the trajectory in memory."""
import gzip
import hashlib
import json
import math
import re
from pathlib import Path
from xml.etree import ElementTree as ET

METRICS = ("lifts", "stand300", "delay", "not_finished")


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def xml_open(path):
    return gzip.open(path, "rb") if str(path).endswith(".gz") else open(path, "rb")


def demand(path):
    """Explicit vehicles only; departure instructions and driver types must match."""
    cars, types = {}, []
    with xml_open(path) as stream:
        for _, item in ET.iterparse(stream):
            if item.tag in ("vType", "vTypeDistribution"):
                types.append(ET.tostring(item, encoding="unicode").strip())
            if item.tag in ("flow", "trip", "person", "personFlow"):
                raise ValueError("expand demand to explicit vehicles first")
            if item.tag == "vehicle":
                attrs = {k: v for k, v in item.attrib.items() if k != "route"}
                car = attrs.pop("id")
                depart = float(attrs["depart"])
                if not math.isfinite(depart) or car in cars:
                    raise ValueError("duplicate car or invalid departure")
                cars[car] = attrs
                item.clear()
    if not cars:
        raise ValueError("empty demand")
    type_hash = hashlib.sha256(json.dumps(sorted(types)).encode()).hexdigest()
    for attrs in cars.values():
        attrs["type_definitions_sha256"] = type_hash
    return cars


def trips(path, cars, begin, end):
    out = {}
    with xml_open(path) as stream:
        for _, item in ET.iterparse(stream):
            if item.tag != "tripinfo":
                continue
            car = item.attrib["id"]
            if car not in cars or car in out:
                raise ValueError("unknown or duplicate tripinfo car")
            values = {k: float(item.attrib[k]) for k in
                      ("depart", "arrival", "timeLoss", "departDelay")}
            if not all(math.isfinite(v) for v in values.values()):
                raise ValueError("non-finite tripinfo")
            if float(cars[car]["depart"]) < begin or float(cars[car]["depart"]) >= end:
                raise ValueError("scheduled car outside observation window")
            if values["depart"] >= end or values["arrival"] >= end:
                raise ValueError("tripinfo outside observation window")
            arrived_without_departure = values["depart"] < 0 <= values["arrival"]
            arrived_too_early = (values["arrival"] >= 0
                                 and values["arrival"] < values["depart"])
            if arrived_without_departure or arrived_too_early:
                raise ValueError("invalid trip chronology")
            if values["depart"] >= 0 and values["depart"] < float(cars[car]["depart"]) - 0.001:
                raise ValueError("car departed before its schedule")
            values["removed"] = item.get("vaporized", "") not in ("", "end")
            out[car] = values
            item.clear()
    if set(out) != set(cars):
        raise ValueError("tripinfo must include all cars, including undeparted")
    return out


def teleport_windows(text, end, begin=0):
    windows, opened = {}, {}
    for line in text.splitlines():
        start = re.search(r"Teleporting vehicle '([^']+)'.*time=([0-9.]+)", line)
        stop = re.search(r"Vehicle '([^']+)' (?:ends teleporting|teleports beyond arrival edge).*time=([0-9.]+)", line)
        if "Teleporting vehicle '" in line and start is None:
            raise ValueError("missing teleport time")
        if start:
            car, t = start.group(1), float(start.group(2).rstrip("."))
            if not begin <= t < end:
                raise ValueError("teleport outside observation window")
            if car in opened:
                raise ValueError("overlapping teleport records")
            opened[car] = t
        elif stop:
            car, t = stop.group(1), float(stop.group(2).rstrip("."))
            if car not in opened:
                raise ValueError("teleport ending without a start")
            if not opened[car] <= t <= end:
                raise ValueError("invalid teleport chronology")
            windows.setdefault(car, []).append((opened.pop(car), t))
    for car, t in opened.items():
        windows.setdefault(car, []).append((t, end))
    return windows


def stands(path, trip, begin, end, step, teleports=None):
    """Count unique cars with >=300 consecutive sampled seconds below 0.1 m/s."""
    if step <= 0 or not math.isclose((end - begin) / step, round((end - begin) / step)):
        raise ValueError("window must contain whole steps")
    active, counted = {}, set()
    teleports = teleports or {}
    expected_t = begin
    with xml_open(path) as stream:
        context = ET.iterparse(stream, events=("start", "end"))
        _, root = next(context)
        for event, frame in context:
            if event != "end" or frame.tag != "timestep":
                continue
            t = float(frame.attrib["time"])
            if not math.isclose(t, expected_t, abs_tol=1e-7):
                raise ValueError("missing, duplicate or out-of-order FCD step")
            expected_t += step
            current, ids = {}, set()
            for car in frame:
                name, speed = car.attrib["id"], float(car.attrib["speed"])
                if name not in trip or name in ids or not math.isfinite(speed) or speed < 0:
                    raise ValueError("invalid FCD car or speed")
                ids.add(name)
                if speed < 0.1:
                    reset = any(t - step < start <= t for start, _ in teleports.get(name, []))
                    current[name] = t if reset else active.get(name, t)
                    if t - current[name] >= 300 - 1e-7:
                        counted.add(name)
            # FCD excludes the step in which a vehicle arrives.
            expected = {car for car, row in trip.items() if row["depart"] >= 0
                        and row["depart"] <= t + 1e-7
                        and (row["arrival"] < 0 or row["arrival"] > t + 1e-7)
                        and not any(start <= t < stop for start, stop in teleports.get(car, []))}
            if ids != expected:
                raise ValueError("incomplete FCD vehicle coverage (or teleport gap)")
            active = current
            root.clear()
    if not math.isclose(expected_t, end, abs_tol=1e-7):
        raise ValueError("empty or truncated FCD")
    return counted


def collect(routes, tripinfo, fcd, log, begin, end, step):
    cars = demand(routes)
    trip = trips(tripinfo, cars, begin, end)
    text = Path(log).read_text()
    ended = re.search(r"Simulation ended at time: ([0-9]+(?:\.[0-9]+)?)", text)
    if ended is None or not math.isclose(float(ended.group(1)), end, abs_tol=1e-7):
        raise ValueError("missing or incomplete SUMO log")
    if "Error:" in text:
        raise ValueError("SUMO log contains an error")
    lifted = re.findall(r"Teleporting vehicle '([^']+)'", text)
    if any(car not in cars for car in lifted):
        raise ValueError("unknown lifted car")
    standing = stands(fcd, trip, begin, end, step, teleport_windows(text, end, begin))
    unfinished = {car for car, row in trip.items() if row["arrival"] < 0 or row["removed"]}
    never = {car for car, row in trip.items() if row["depart"] < 0}
    censored = unfinished | set(lifted)
    lower = 0.0
    upper = 0.0
    for car, row in trip.items():
        elapsed = end - float(cars[car]["depart"])
        if row["depart"] < 0:
            observed = elapsed
        else:
            if row["timeLoss"] < 0 or row["departDelay"] < 0:
                raise ValueError("negative entered-car delay")
            observed = row["timeLoss"] + row["departDelay"]
        if observed > elapsed + 1e-6:
            raise ValueError("reported delay exceeds scheduled window")
        lower += observed
        upper += elapsed if car in censored else observed
    lower /= len(cars)
    upper /= len(cars)
    return {"status": "VERIFIED", "source": "SUMO output; SOFTWARE TEST",
            "scheduled": len(cars), "never_entered": len(never),
            "lifted_cars": len(set(lifted)), "censored_delay_cars": len(censored),
            "values": {"lifts": len(lifted), "stand300": len(standing),
                       "delay": lower, "not_finished": len(unfinished)},
            "delay_lower": lower, "delay_upper": upper,
            "stand300_ids": sorted(standing),
            "inputs": {str(p): digest(p) for p in (routes, tripinfo, fcd, log)}}
