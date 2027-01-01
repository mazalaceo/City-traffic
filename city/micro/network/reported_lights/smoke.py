"""One isolated car per movement, separated by two complete cycles."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import xml.etree.ElementTree as ET

from common import DATA, HERE, NET, PROGRAMS, SUMO_ROOT, TARGET, checksum, events, write_json
from runner import memory_check
from safety_budget import charge_check


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--west-right", action="store_true")
    ap.add_argument("--only", choices=("baseline",) + PROGRAMS)
    ap.add_argument("--timeout", type=float, default=1190)
    args = ap.parse_args()
    if not 0 < args.timeout <= 1190:
        raise ValueError("Timeout must be between zero and 1190 seconds")
    g = json.loads((HERE / "evidence/geometry.json").read_text())
    folder = HERE / "work/smoke"
    folder.mkdir(parents=True, exist_ok=True)
    root = ET.Element("routes")
    for t in g["turns"]:
        v = ET.SubElement(root, "vehicle", id=f"movement_{t['index']}", depart=str(t["index"] * 180),
                          departLane=t["fromLane"], departPos="base", departSpeed="0")
        ET.SubElement(v, "route", edges=t["from"] + " " + t["to"])
    ET.ElementTree(root).write(folder / "cars.xml", encoding="unicode")
    names = PROGRAMS if args.west_right else ("baseline",) + PROGRAMS
    for kind in names:
        if args.only and kind != args.only:
            continue
        name = kind + ("_west_right" if args.west_right else "")
        net = args.data / NET if kind == "baseline" else HERE / "work" / (name + ".net.xml.gz")
        memory = memory_check()
        command = [str(SUMO_ROOT / "bin/sumo"), "-n", os.path.relpath(net), "-r", os.path.relpath(folder / "cars.xml"),
                   "--end", "3060", "--threads", "1", "--no-step-log", "true",
                   "--time-to-teleport", "300", "--log", os.path.relpath(folder / "sumo.log"),
                   "--tripinfo-output", os.path.relpath(folder / "tripinfo.xml"),
                   "--tripinfo-output.write-unfinished", "true", "--tripinfo-output.write-undeparted", "true"]
        begun = time.monotonic()
        with charge_check("smoke_" + name, args.timeout):
            done = subprocess.run(command, capture_output=True, text=True, timeout=args.timeout)
        trips = ET.parse(folder / "tripinfo.xml").getroot().findall("tripinfo") if done.returncode == 0 else []
        lifted = events(folder / "sumo.log")
        collisions = "collision with vehicle" in (folder / "sumo.log").read_text()
        passed = done.returncode == 0 and len(trips) == 17 and all(float(t.get("arrival")) >= 0 for t in trips) and not lifted and not collisions
        result = dict(status="VERIFIED SOFTWARE TEST", name=name, passed=passed, movements=len(trips),
                      finished=sum(float(t.get("arrival")) >= 0 for t in trips), lifts=lifted, collisions=collisions,
                      available_mb=memory, elapsed_s=round(time.monotonic() - begun, 3), net_sha256=checksum(net),
                      trip_sha256=checksum(folder / "tripinfo.xml") if trips else None,
                      returncode=done.returncode, internal_signal_gate="one junction, external stop lines only")
        write_json(HERE / "evidence" / ("smoke_" + name + ".json"), result)
        print(name, "PASS" if passed else "FAIL", result["finished"], "/ 17", result["elapsed_s"], "seconds", flush=True)
        if not passed:
            raise ValueError("Isolated movement gate failed")


if __name__ == "__main__":
    main()
