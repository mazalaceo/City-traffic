"""Table of lifts at the place in all 60 saved logs. Reads logs only, runs no simulation."""
import csv
import json
from collections import Counter

from common import (FAMILIES, HERE, OTHER_NODES, events, lifts_at, mornings, pick, read_edges, window)


def main():
    edges = read_edges()
    rows, detail = [], []
    for m in mornings():
        lifts = events(m["folder"] / "sumo.log")
        here = lifts_at(lifts, edges)
        rows.append(dict(id=m["id"], family=m["family"], day=m["day"], chance=m["chance"],
                         lifts=len(here), other_light_nodes=len(lifts_at(lifts, edges, OTHER_NODES)),
                         city_lifts=len(lifts), first_time=here[0]["time"] if here else ""))
        detail += [dict(id=m["id"], time=e["time"], vehicle=e["vehicle"], lane=e["lane"], reason=e["reason"])
                   for e in here]
    out = HERE / "evidence"
    out.mkdir(exist_ok=True)
    for name, data in (("mornings.csv", rows), ("lifts.csv", detail)):
        with (out / name).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, data[0])
            writer.writeheader()
            writer.writerows(data)
    for family in FAMILIES:
        mine = [r for r in rows if r["family"] == family]
        hit = [r["lifts"] for r in mine if r["lifts"]]
        print(family, "mornings with a lift here:", len(hit), "of", len(mine),
              "| counts:", sorted(r["lifts"] for r in mine), "| total", sum(hit),
              "| other light nodes", sum(r["other_light_nodes"] for r in mine))
    print("total at place", sum(r["lifts"] for r in rows), "of city", sum(r["city_lifts"] for r in rows))
    print("by lane", dict(Counter(d["lane"] for d in detail)))
    print("by reason", dict(Counter(d["reason"] for d in detail)))
    bad, good = pick(rows)
    cases = [dict(role="bad", id=b["id"], lifts=b["lifts"], first_lift=b["first_time"], paired=b["id"],
                  window=window(b["first_time"])) for b in bad]
    first = {b["id"]: b["first_time"] for b in bad}
    cases += [dict(role="good", id=g["id"], lifts=0, first_lift="", paired=g["paired"],
                   window=window(first[g["paired"]])) for g in good]
    (out / "cases.json").write_text(json.dumps(cases, indent=1) + "\n")
    for c in cases:
        print(c["role"], c["id"], c["lifts"], c["first_lift"], c["window"], "paired", c["paired"])


if __name__ == "__main__":
    main()
