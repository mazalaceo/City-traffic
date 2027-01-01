"""Print compact review numbers from completed evidence, without a simulation."""

from collections import Counter
import argparse
import csv
import json
from pathlib import Path

from diagnose import HERE, checksum, events, settings, write_json

OUT = HERE / "evidence"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,required=True)
    args = parser.parse_args()
    mornings = list(csv.DictReader((OUT / "mornings.csv").open()))
    area = json.loads((OUT / "area_events.json").read_text())
    facts = json.loads((OUT / "facts.json").read_text())
    old = json.loads((OUT / "bench60.json").read_text())
    checks = {}
    for place, f in facts["places"].items():
        checks[place] = dict(
            same_requests={n:node["requests"] == old["nodes"][n]["requests"] for n,node in f["nodes"].items()},
            same_lights={t:logic == old["lights"].get(t) for t,logic in f["lights"].items()})
    write_json(OUT / "bench_comparison.json", checks)
    print("VERIFIED SOFTWARE TEST audit; no street validation")
    sources = json.loads((OUT / "sources.json").read_text())
    source_lifts = 0
    collisions = []
    for rid,source in sources.items():
        folder = args.data / source["source"]
        assert checksum(folder / "sumo.log") == source["log_sha256"]
        assert settings(folder / "tripinfo.xml")["seed"] == source["seed"]
        lifted = events(folder / "sumo.log")
        source_lifts += len(lifted)
        collisions.extend(dict(id=rid,**e) for e in lifted if "collision" in e["reason"])
    print("source logs:",len(sources),"unchanged checksums and seeds;",source_lifts,"parsed lifts; none ignored")
    write_json(OUT / "source_collision_lifts.json",collisions)
    print("source collision-related lifts:",len(collisions))
    city = sum(int(r["city_lifts"]) for r in mornings if r["place"] == "chingelt")
    assert city == source_lifts
    exact = sum(int(r["exact_lifts"]) for r in mornings)
    near = sum(int(r["area_lifts"]) for r in mornings)
    print("source lift events:",city,"named groups:",exact,"areas:",near,f"({100*near/city:.2f}%)")
    for place in facts["places"]:
        rows = [r for r in mornings if r["place"] == place]
        print(place,dict(Counter(r["class"] for r in rows)),"area events",sum(int(r["area_lifts"]) for r in rows))
    early = Counter()
    for row in mornings:
        if row["place"] == "zaluu" and row["class"] == "bad":
            early.update({(e["lane"],e["reason"]) for e in area[row["id"]+":zaluu"]["area"][:3]})
    print("Zaluu first-three lanes across 10 bad source mornings:",dict(early))
    lane_counts = Counter()
    for key,value in area.items():
        if key.endswith(":chingelt") and key.startswith("N_"):
            lane_counts.update(e["lane"] for e in value["exact"])
    print("Chingelt N event lanes:",dict(lane_counts))
    validations = [json.loads(p.read_text()) for p in (OUT / "replays").glob("*/validation.json")]
    assert len(validations) == 15 and all(v["passed"] and not v["empty_prefix"] for v in validations)
    print("exact replay prefixes:",len(validations),"equal nonempty lift sequences; events",sum(v["actual"] for v in validations),
          "maximum wall seconds",max(v["seconds"] for v in validations))
    isolation = json.loads((OUT / "isolation/summary.json").read_text())
    print("isolated trials:",isolation["passed"],"/",isolation["trials"],"passed; failures",len(isolation["failures"]))
    print("bench60 request and light comparisons:",all(all(v.values()) for c in checks.values() for v in c.values()))
    size = sum(p.stat().st_size for p in HERE.rglob("*") if p.is_file())
    assert size < 400_000_000
    print("owned folder bytes:",size,"< 400000000")


if __name__ == "__main__":
    main()
