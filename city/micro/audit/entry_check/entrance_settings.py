"""Record exact entry instruction categories and numeric ranges per road."""

from collections import defaultdict
import math
import xml.etree.ElementTree as ET

from measure_runs import HERE, ROOT, save
from entry_summary import load_completed


def main():
    runs = load_completed()
    rows, seen = [], set()
    for run in runs:
        job = run["fingerprint"]["job"]
        key = job["name"], run["fingerprint"]["routes"]
        if key in seen:
            continue
        seen.add(key)
        path = ROOT / job["routes"]
        root = ET.parse(path).getroot()
        named = {r.get("id"): r.get("edges").split() for r in root.findall("route")}
        by_edge = defaultdict(lambda: {field: [] for field in ("departPos", "departLane", "departSpeed")})
        for car in root.findall("vehicle"):
            if float(car.get("depart")) >= job["end"]:
                continue
            route = car.find("route")
            edges = route.get("edges").split() if route is not None else named[car.get("route")]
            for field in by_edge[edges[0]]:
                by_edge[edges[0]][field].append(car.get(field, "unset"))
        entrances = {}
        for edge, fields in by_edge.items():
            result = dict(lane_lengths_m=run["by_entrance"][edge]["lane_lengths_m"])
            for field, values in fields.items():
                numbers, words = [], {}
                for value in values:
                    try:
                        number = float(value)
                    except ValueError:
                        words[value] = words.get(value, 0) + 1
                    else:
                        if not math.isfinite(number):
                            raise ValueError("Nonfinite origin instruction")
                        numbers.append(number)
                if numbers:
                    words["numeric"] = dict(count=len(numbers), minimum=min(numbers), maximum=max(numbers))
                result[field] = words
            entrances[edge] = result
        rows.append(dict(case=job["name"], route_sha256=run["fingerprint"]["routes"],
                         seeds=[r["fingerprint"]["job"]["seed"] for r in runs
                                if r["fingerprint"]["job"]["name"] == key[0]
                                and r["fingerprint"]["routes"] == key[1]], entrances=entrances))
    save(HERE / "evidence/entrances.json.gz", dict(status="VERIFIED XML instructions; unset means omitted",
                                                settings=rows))
    print("VERIFIED entry settings:", len(rows), "case/schedule combinations,", sum(len(r["entrances"]) for r in rows), "entrance rows")


if __name__ == "__main__":
    main()
