"""Compare two one-day SOFTWARE TEST runs directly, including the saved stop counter."""
import json
import sys
import xml.etree.ElementTree as ET
from itertools import zip_longest
from pathlib import Path

import numpy as np


def without_clocks(rows):
    return [{k: v for k, v in row.items() if k not in ("sumo_s", "total_s")} for row in rows]


def compare_memory(before, after):
    """Including metadata, which the original reference checksum did not cover."""
    with np.load(before / "state.npz") as old, np.load(after / "state.npz") as new:
        assert sorted(old.files) == sorted(new.files)
        for name in old.files:
            if name == "meta":
                continue
            a, b = old[name], new[name]
            assert a.shape == b.shape and a.dtype == b.dtype, name
            assert a.tobytes() == b.tobytes(), name
        a, b = json.loads(str(old["meta"])), json.loads(str(new["meta"]))
        for data in (a, b):
            data["summaries"] = without_clocks(data["summaries"])
        assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
        for folder in (before, after):
            days = (folder / "days.jsonl").read_text().splitlines()
            rows = without_clocks(json.loads(line) for line in days)
            assert json.dumps(rows, sort_keys=True) == json.dumps(a["summaries"], sort_keys=True)
            if "diagnostics" in a:
                details = (folder / "details.jsonl").read_text().splitlines()
                assert [json.loads(line) for line in details] == a["diagnostics"]


def measurements(path):
    for _, el in ET.iterparse(path):
        if el.tag == "interval":
            yield el.attrib.copy()
        elif el.tag == "edge":
            yield tuple(el.get(k) for k in ("id", "sampledSeconds", "speed", "left", "arrived", "waitingTime"))
        el.clear()


def compare(before, after):
    compare_memory(before, after)
    a, b = before / "day_001", after / "day_001"
    assert (a / "routes.rou.xml").read_bytes() == (b / "routes.rou.xml").read_bytes()
    old, new = a / "edges.xml", b / "edges.xml"
    assert new.stat().st_size < old.stat().st_size
    count = 0
    for left, right in zip_longest(measurements(old), measurements(new)):
        count += 1
        assert left == right, (count, left, right)
    assert count > 0
    print("Plans, daily values except clocks, checkpoint arrays and metadata match")
    print("Matching edge and interval records", count)
    for name in ("day_001/edges.xml", "state.npz"):
        print(name, (before / name).stat().st_size, (after / name).stat().st_size)


if __name__ == "__main__":
    compare(Path(sys.argv[1]), Path(sys.argv[2]))
