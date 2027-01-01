"""Separate outside waiting and road delay. SOFTWARE TEST measurements only."""

import gzip
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def entry_guard(trip_file, route_file, limit_s=60.0, end_s=None):
    """Return per-entrance lower bounds; refuse incomplete trip accounting."""
    if not math.isfinite(limit_s) or limit_s < 0:
        raise ValueError("The warning limit must be finite and nonnegative")
    trip_file, route_file = Path(trip_file), Path(route_file)
    with (gzip.open if trip_file.suffix == ".gz" else open)(trip_file, "rb") as stream:
        head = stream.read(65536).decode("utf-8")
    if end_s is None:
        found = re.search(r'<end\s+value="([^"]+)"', head)
        if found:
            end_s = float(found[1])
    if end_s is not None and (not math.isfinite(end_s) or end_s < 0):
        raise ValueError("The end time must be finite and nonnegative")

    with (gzip.open if route_file.suffix == ".gz" else open)(route_file, "rb") as stream:
        root = ET.parse(stream).getroot()
    named, cars = {}, {}
    for element in root:
        if element.tag in ("flow", "trip", "routeDistribution"):
            raise ValueError("Explicit individual vehicle routes required")
        if element.tag == "route":
            name = element.get("id")
            if not name or name in named or not element.get("edges", "").split():
                raise ValueError("Missing or duplicate named route")
            named[name] = element.get("edges").split()
    for car in root.findall("vehicle"):
        name = car.get("id")
        due = float(car.get("depart"))
        if not name or name in cars or not math.isfinite(due) or due < 0:
            raise ValueError("Invalid or duplicate scheduled vehicle")
        inline = car.findall("route")
        if car.find("routeDistribution") is not None or len(inline) > 1:
            raise ValueError("Ambiguous vehicle route")
        if car.get("route") and inline:
            raise ValueError("Both inline and named vehicle route")
        edges = inline[0].get("edges", "").split() if inline else named.get(car.get("route"))
        if not edges:
            raise ValueError("Missing vehicle route")
        cars[name] = (due, edges[0])
    due_cars = {name: row for name, row in cars.items() if end_s is None or row[0] < end_s}
    result, seen = {}, set()
    for due, edge in due_cars.values():
        if edge not in result:
            result[edge] = dict(scheduled=0, entered=0, never_entered=0, waiting_to_enter_s=0.0,
                                delay_on_road_s=0.0, max_wait_s=0.0, entries_5min={})
        result[edge]["scheduled"] += 1
    with (gzip.open if trip_file.suffix == ".gz" else open)(trip_file, "rb") as stream:
        context = ET.iterparse(stream, events=("start", "end"))
        _, root = next(context)
        for event, trip in context:
            if event != "end" or trip.tag != "tripinfo":
                continue
            name = trip.get("id")
            if name not in cars or name in seen:
                raise ValueError("Unknown or duplicate trip record")
            seen.add(name)
            if name not in due_cars:
                if float(trip.get("depart")) >= 0:
                    raise ValueError("Future scheduled car entered before end")
                root.clear()
                continue
            due, edge = due_cars[name]
            row = result[edge]
            depart, wait, loss = (float(trip.get(k)) for k in ("depart", "departDelay", "timeLoss"))
            if not all(math.isfinite(v) for v in (depart, wait, loss)):
                raise ValueError("Nonfinite trip measurement")
            if depart < 0:
                row["never_entered"] += 1
                if end_s is not None:
                    wait = end_s - due
                elif wait < 0:
                    raise ValueError("Need end_s to measure an undeparted car")
            else:
                if depart < due or wait < 0 or loss < 0 or (end_s is not None and depart >= end_s):
                    raise ValueError("Inconsistent entered trip measurement")
                row["entered"] += 1
                row["delay_on_road_s"] += loss
                bucket = int(depart // 300)
                row["entries_5min"][bucket] = row["entries_5min"].get(bucket, 0) + 1
            row["waiting_to_enter_s"] += wait
            row["max_wait_s"] = max(row["max_wait_s"], wait)
            root.clear()
    if seen & due_cars.keys() != due_cars.keys():
        raise ValueError("Missing due trip records; enable unfinished and undeparted output")
    for row in result.values():
        row["mean_wait_s"] = row["waiting_to_enter_s"] / row["scheduled"]
        row["road_mean_per_entered_s"] = row["delay_on_road_s"] / row["entered"] if row["entered"] else None
        row["warning"] = "ENTRANCE TOO SHORT OR TOO FULL" if row["mean_wait_s"] > limit_s else None
        row["waiting_is_lower_bound"] = bool(row["never_entered"])
    return result
