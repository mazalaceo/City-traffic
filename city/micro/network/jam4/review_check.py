"""Second count, written by the reviewer without the other scripts here. Reads saved logs and routes only (a few seconds).

It asks: how many lifts at the place, and how many cars leave Peace Avenue by one slip road and come straight back by the other?
Use: DATA_ROOT=/home/lane/data python3 review_check.py        SOFTWARE TEST, not real traffic.
"""
import gzip
import os
import re
from pathlib import Path

DATA = Path(os.environ.get("DATA_ROOT", "/home/lane/data"))
PLACE = ("cluster_1270396026_2513512815", "1241686844")
SLIP_IN, SLIP_OUT = "111527413#0", "108195270"
LIFT = re.compile(r"Teleporting vehicle '([^']+)';.*lane='([^']+)'.*time=(\d+\.?\d*)")


def roads_ending_here():
    with gzip.open(DATA / "v25p/working.net.xml.gz", "rt") as net:
        return {m[1] for line in net if (m := re.search(r'<edge id="([^"]+)" from="[^"]*" to="([^"]+)"', line)) and m[2] in PLACE}


def main():
    ending, total, here = roads_ending_here(), 0, 0
    for log in sorted((DATA / "learned").glob("[DN]_s*/*/sumo.log")):
        if log.parent.name == "first_morning":
            continue                                    # the morning before any route learning: not one of the 60
        lifts = [m.groups() for line in log.open(errors="replace") if (m := LIFT.search(line))]
        local = [x for x in lifts if x[1].rsplit("_", 1)[0] in ending or x[1].startswith(tuple(f":{p}_" for p in PLACE))]
        total, here = total + len(lifts), here + len(local)
        if local:
            print(f"{log.parent.parent.name}/{log.parent.name}: {len(local)} lifts, first {local[0]}")
    print("lifts at the place", here, "of", total, "in the city")
    for file in sorted((DATA / "learned").glob("*/day_*/routes.rou.xml")):
        loop = straight = 0
        for line in file.open():
            if m := re.search(r'edges="([^"]+)"', line):
                loop += f"{SLIP_IN} {SLIP_OUT}" in m[1]
                straight += "1527901566 1057499911" in m[1]
        print(f"{file.parent.parent.name}/{file.parent.name}: loop through both slip roads {loop}, straight on at the light {straight}")


if __name__ == "__main__":
    main()
