"""First recorded long wait at each place, kept separate by run and seed."""
import csv
import re
import sys
from collections import Counter
from itertools import groupby
from xml.etree import ElementTree as ET

from routes import NEW, OLD, SEEDS, WORK, elements, folder, sample, write


def events(log):
    pattern = (r"Teleporting vehicle '([^']+)'; waited too long "
               r"\((jam|yield|wrong lane)\), lane='([^']+)', time=(\d+(?:\.\d+)?)")
    rows = []
    for line in log.splitlines():
        if "Teleporting vehicle" not in line:
            continue
        match = re.search(pattern, line)
        if not match:
            raise ValueError(line)
        car, reason, lane, t = match.groups()
        rows.append(dict(car=car, reason=reason, lane=lane, second=int(float(t))))
    return rows


def validate(case, seed, schedule):
    path = folder(case, seed)
    rows = events((path / "sumo.log").read_text())
    stats = path / "stats.xml"
    opts = dict(re.findall(r'<([\w.-]+) value="([^"]*)"', stats.read_text().split("-->")[0]))
    assert int(opts["seed"]) == seed and opts["time-to-teleport"] == "300"
    root = ET.parse(stats)
    assert float(root.find("performance").get("end")) == 7200
    v = root.find("vehicles")
    assert int(v.get("loaded")) == int(v.get("inserted")) + int(v.get("waiting")) == len(schedule)
    assert int(v.get("inserted")) == int(root.find("vehicleTripStatistics").get("count")) + int(v.get("running"))
    assert int(root.find("safety").get("collisions")) == 0
    assert all(r["car"] in schedule and float(schedule[r["car"]]) <= r["second"] for r in rows)
    reasons = Counter(r["reason"] for r in rows)
    lifts = root.find("teleports")
    assert len(rows) == int(lifts.get("total"))
    for key in ("jam", "yield", "wrong lane"):
        assert reasons[key] == int(lifts.get(key.replace("wrong lane", "wrongLane")))
    return rows


def site(lane, ends, cuts):
    edge = lane.rsplit("_", 1)[0]
    if edge.startswith(":"):
        node = edge[1:].rsplit("_", 1)[0]
        return cuts.get(node, node), node
    return ends[edge.split("~")[0]], edge


def episodes(rows, gap=330):
    order = sorted(rows, key=lambda x: (x["place"], x["second"], x["car"]))
    for _, group in groupby(order, lambda x: x["place"]):
        jam = []
        for row in group:
            if jam and row["second"] - jam[-1]["second"] > gap:
                yield jam
                jam = []
            jam.append(row)
        yield jam


def distinct(rows):
    return len({r["car"] for r in rows})


def main(full):
    ends = {e.get("id"): e.get("to") for net in (NEW, OLD) for e in elements(net)      # the old map's end where both have the road
            if e.tag == "edge" and e.get("to")}
    # One lift inside a newly inserted junction on this approach.
    cuts = {"10206859667": ends["386644347#2"]}
    details, jams, places = [], [], []
    ranking = Counter()
    if full:
        with open(WORK / "exceptions.csv") as f:
            fallback = {(int(r["seed"]), r["car"]) for r in csv.DictReader(f) if int(r["fallback"])}
    for seed in SEEDS:
        control = Counter()
        totals = []
        counts = {}
        for case in (["control", "map", "translated"] if full else ["control", "map"]):
            times = {v: t for v, (t, _) in sample(case, seed).items()}
            if case == "control":
                schedule = times
            assert times == schedule
            rows = validate(case, seed, times)
            n = distinct(rows)
            totals.append(n)
            print(seed, case, len(rows), "events", n, "cars", Counter(r["reason"] for r in rows))
            if case != "control":
                print("gate", "PASS" if n <= totals[0] * 1.25 else "FAIL", "limit", int(totals[0] * 1.25))
            if full:
                print("fallback cars lifted", distinct([r for r in rows if (seed, r["car"]) in fallback]))
            if case == "translated":
                write("translated_lifts_%s.csv" % seed, rows)
                continue
            for row in rows:
                row["place"], _ = site(row["lane"], ends, cuts if case == "map" else {})
            first_place = {}
            for r in sorted(rows, key=lambda r: r["second"]):
                first_place.setdefault(r["car"], r["place"])
            counts[case] = Counter(first_place.values())
            seen = set()
            for i, jam in enumerate(episodes(rows)):
                first = jam[0]
                place = first["place"]
                key = f"{case}-{seed}-{i+1}"
                ties = [r["car"] for r in jam if r["second"] == first["second"]]
                jams.append(dict(episode=key, place=place, cars=distinct(jam), lifts=len(jam),
                                 first_lift=first["second"], last_lift=jam[-1]["second"],
                                 first_cars=" ".join(ties), first_lane=first["lane"],
                                 first_reason=first["reason"],
                                 control_place_cars=control[place] if case == "map" else ""))
                for row in jam:
                    details.append(dict(episode=key, **row))
                    seen.add((place, row["car"]))
            if case == "control":
                control.update(p for p, v in seen)
            else:
                ranking.update(p for p, v in seen)
        for place in sorted(set(counts["map"]) | set(counts["control"])):
            a, b = counts["control"][place], counts["map"][place]
            places.append(dict(seed=seed, place=place, control=a, new=b, gap=b-a))
        if full:
            a, b, c = totals
            print("mixed minus frozen", c-a, "planned minus mixed", b-c, "gap", b-a)
    write("places.csv", sorted(places, key=lambda x: -x["gap"]))
    write("episodes.csv", jams)
    write("lifts.csv", details)
    print("top places", ranking.most_common(6))


if __name__ == "__main__":
    main("--full" in sys.argv)
