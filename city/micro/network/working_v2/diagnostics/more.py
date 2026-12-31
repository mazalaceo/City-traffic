"""DIAGNOSTIC, not a model: add cars of the same kind until the kilometres equal those of another set of trips.

python3 diagnostics/more.py MAP.net.xml.gz TRIPS.rou.xml EXTRA.rou.xml GOAL.rou.xml OUT.rou.xml        (run from working_v2)
"""
import random
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, '.')
from common import SUMO_HOME            # noqa: F401  (puts sumolib on the path)
import sumolib

net_file, trips, extra, goal, out = sys.argv[1:]
net = sumolib.net.readNet(net_file)


def cars(path):
    return {v.get("id"): v for v in ET.parse(path).getroot().iter("vehicle")}


def km(v):
    return sum(net.getEdge(e).getLength() for e in v.find("route").get("edges").split()) / 1000


chosen, spare = cars(trips), cars(extra)
wanted = sum(km(v) for v in cars(goal).values())
have = sum(km(v) for v in chosen.values())
order = sorted(set(spare) - set(chosen))
random.Random(1).shuffle(order)
print("km now", round(have), "wanted", round(wanted), "cars", len(chosen))
for name in order:
    if have >= wanted:
        break
    chosen[name] = spare[name]
    have += km(spare[name])
root = ET.Element("routes")
root.extend(sorted(chosen.values(), key=lambda v: float(v.get("depart"))))
ET.ElementTree(root).write(out)
print("km after", round(have), "cars", len(chosen))
