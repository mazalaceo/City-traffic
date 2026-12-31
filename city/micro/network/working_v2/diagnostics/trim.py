"""DIAGNOSTIC, not a model: same cars and routes, but the small-street part at each end is cut off.

python3 diagnostics/trim.py MAP.net.xml.gz SAMPLE.rou.xml OUT.rou.xml        (run from working_v2)
"""
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, '.')
from common import SUMO_HOME            # noqa: F401  (puts sumolib on the path)
import sumolib

SMALL = ("residential", "service", "living", "unclass", "track")
net_file, trips, out = sys.argv[1:]
net = sumolib.net.readNet(net_file)
count = {"cars": 0, "start cut": 0, "end cut": 0, "never on a main road": 0}
tree = ET.parse(trips)
for car in tree.getroot().iter("vehicle"):
    count["cars"] += 1
    route = car.find("route")
    roads = route.get("edges").split()
    main = [i for i, road in enumerate(roads) if not any(s in net.getEdge(road).getType() for s in SMALL)]
    if not main:                        # stays on small streets: left as it is
        count["never on a main road"] += 1
        continue
    first, last = main[0], main[-1]
    if first > 0:
        car.set("departPos", "base")    # start at the beginning of the first main road
        count["start cut"] += 1
    if last < len(roads) - 1:
        car.set("arrivalPos", "max")    # stop at the end of the last main road
        count["end cut"] += 1
    if first == last == 0 and "arrivalPos" in car.attrib:
        car.set("departPos", "base")    # one road left: never start behind the finish
    route.set("edges", " ".join(roads[first:last + 1]))
tree.write(out)
print(count)
