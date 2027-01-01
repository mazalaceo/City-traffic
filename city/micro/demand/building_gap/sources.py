"""Read only public map/building inputs, recording their evidence coverage."""
import argparse
import json
from collections import Counter
from pathlib import Path

from common import HERE, digest, save


def inspect(data):
    import pyarrow.parquet as pq
    buildings = data / "ub_buildings.parquet"
    table = pq.read_table(buildings, columns=["subtype", "class", "num_floors"], use_threads=False)
    result = dict(status="VERIFIED input coverage; tags are MAPPED (OpenStreetMap)",
                  buildings=dict(rows=table.num_rows,
                                 missing={key: table[key].null_count for key in table.column_names}),
                  inputs={buildings.name: digest(buildings)})
    for name in ("places.json", "osm/roads.json", "osm/relations.json"):
        path = data / name
        values = json.loads(path.read_text())["elements"]
        counts = Counter()
        for value in values:
            tags = value.get("tags", {})
            counts["type:" + value["type"]] += 1
            for key in ("parking", "access", "entrance", "barrier", "building", "building:levels",
                        "lanes", "maxspeed", "oneway", "turn:lanes", "restriction"):
                if key in tags:
                    counts["tag:" + key] += 1
            if tags.get("amenity") == "parking":
                counts["amenity=parking"] += 1
            if tags.get("barrier") in ("gate", "lift_gate", "swing_gate", "sliding_gate"):
                counts["gate_tag"] += 1
        result[name] = dict(elements=len(values), coverage=dict(counts))
        result["inputs"][name] = digest(path)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.data)
    save(HERE / "evidence/source_coverage.json", result)
    print(json.dumps(result, sort_keys=True))
