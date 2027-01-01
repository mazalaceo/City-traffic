"""Known-answer SOFTWARE TEST: count rear cars across road cuts."""
import gzip
import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET

from measures import collect, digest

BIN = Path("/usr/local/lib/python3.13/site-packages/sumo/bin")


def command(args):
    done = subprocess.run([str(v) for v in args], capture_output=True, text=True, timeout=1200)
    if done.returncode:
        raise RuntimeError(done.stderr)


def run(folder, pieces, minimal):
    folder.mkdir(parents=True)
    (folder / "nodes.xml").write_text('<nodes>' + ''.join(
        f'<node id="n{i}" x="{100 * i / pieces}" y="0" type="priority"/>' for i in range(pieces + 1)) + '</nodes>')
    (folder / "edges.xml").write_text('<edges>' + ''.join(
        f'<edge id="e{i}" from="n{i}" to="n{i+1}" speed="1" numLanes="1"/>' for i in range(pieces)) + '</edges>')
    command([BIN / "netconvert", "--node-files", folder / "nodes.xml", "--edge-files", folder / "edges.xml",
             "--output-file", folder / "net.xml", "--no-internal-links", "true", "--no-turnarounds", "true"])
    # Each car starts on its suffix of the same 100 m road.
    vehicles = []
    for name, depart, position in (("front", 0, 46), ("rear", 0, 26), ("late", 30, 0)):
        index = min(int(position * pieces / 100), pieces - 1)
        edges = ' '.join(f'e{i}' for i in range(index, pieces))
        local = position - 100 * index / pieces
        vehicles.append(f'<vehicle id="{name}" type="slow" depart="{depart}" departPos="{local}" departSpeed="0.05">'
                        f'<route edges="{edges}"/></vehicle>')
    (folder / "routes.xml").write_text('<routes><vType id="slow" length="1" minGap="1" maxSpeed="0.05" '
                                       'sigma="0" speedFactor="1" accel="1" decel="1"/>' + ''.join(vehicles) + '</routes>')
    args = [BIN / "sumo", "-n", folder / "net.xml", "-r", folder / "routes.xml", "--begin", "0", "--end",
        "301",
            "--step-length", "1", "--seed", "42", "--threads", "1", "--no-step-log", "true",
            "--precision", "17", "--tripinfo-output", folder / "tripinfo.xml",
                "--tripinfo-output.write-unfinished", "true",
            "--tripinfo-output.write-undeparted", "true", "--fcd-output", folder / "fcd.xml.gz", "--log",
                folder / "sumo.log"]
    if minimal:
        args += ["--fcd-output.attributes", "id,speed"]
    (folder / "command.json").write_text(json.dumps([str(v) for v in args], indent=2) + '\n')
    command(args)
    result = collect(folder / "routes.xml", folder / "tripinfo.xml", folder / "fcd.xml.gz",
        folder / "sumo.log", 0, 301, 1)
    if result["stand300_ids"] != ["front", "rear"] or result["values"]["lifts"]:
        raise AssertionError(result)
    lanes = {name: set() for name in ("front", "rear", "late")}
    rear_behind = False
    with gzip.open(folder / "fcd.xml.gz", "rb") as stream:
        for _, frame in ET.iterparse(stream):
            if frame.tag != "timestep":
                continue
            present = {car.attrib["id"]: car.attrib for car in frame}
            assert all(float(car["speed"]) == 0.05 for car in present.values())
            if not minimal:
                for name, car in present.items():
                    lanes[name].add(car["lane"])
                if "front" in present and "rear" in present:
                    rear_behind |= (present["front"]["lane"] == present["rear"]["lane"]
                                    and float(present["front"]["pos"]) > float(present["rear"]["pos"]))
            frame.clear()
    if not minimal:
        assert pieces == 5 or rear_behind
        assert pieces == 1 or len(lanes["front"]) >= 2
        assert pieces != 5 or len(lanes["rear"]) >= 2
    return {"pieces": pieces, "minimal": minimal, "stand300": result["values"]["stand300"],
            "stand300_ids": result["stand300_ids"], "compressed_bytes": (folder / "fcd.xml.gz").stat().st_size,
            "fcd_sha256": digest(folder / "fcd.xml.gz"), "lanes": {k: sorted(v) for k, v in lanes.items()},
            "rear_behind_on_same_lane": rear_behind, "result": result}


def main(target):
    target = Path(target)
    rows = []
    for pieces in (1, 2, 5):
        for minimal in (False, True):
            rows.append(run(target / f"pieces{pieces}_{'minimal' if minimal else 'full'}", pieces, minimal))
    for i in range(0, len(rows), 2):
        assert rows[i+1]["compressed_bytes"] < rows[i]["compressed_bytes"]
    (target / "evidence.json").write_text(json.dumps(rows, indent=2) + '\n')
    for row in rows:
        print(f"pieces={row['pieces']} minimal={row['minimal']} stand300={row['stand300']} bytes={row['compressed_bytes']}")


if __name__ == "__main__":
    main(sys.argv[1])
