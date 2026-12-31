"""Where are cars still lifted after the drivers have learned?  Diagnosis only, SOFTWARE TEST.

DATA=FOLDER python3 late_lifts.py RUN FIRST_DAY     RUN = folder of a learning run with day_NNN/sumo.log
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "mapgap"))
from routes import NEW, elements

roads, kind = {}, {}
for el in elements(NEW):
    if el.tag == "edge" and el.get("from"):
        roads[el.get("id")] = (el.get("from"), el.get("to"), float(el[0].get("length")), el.get("name"),
                               (el.get("type") or "").replace("highway.", ""))
    elif el.tag == "junction" and el.get("type") != "internal":
        kind[el.get("id")] = el.get("type"), float(el.get("x")), float(el.get("y"))
with open(HERE / "pairs.csv") as f:
    pairs = {r[k] for r in csv.DictReader(f) for k in ("junction_a", "junction_b")}
short, names = defaultdict(list), defaultdict(set)
for a, b, length, name, road in roads.values():
    for j in (a, b):
        if length < 5:
            short[j].append((round(length, 1), road))
        if name:
            names[j].add(name)


def lifts(log):
    found = Counter()
    for lane in re.findall(r"Teleporting vehicle '[^']+'.*?lane='([^']+)'", log.read_text()):
        found[lane[1:].rsplit("_", 2)[0] if lane.startswith(":") else roads[lane.rsplit("_", 1)[0]][1]] += 1
    return found


total, days = Counter(), Counter()
for log in sorted(Path(sys.argv[1]).glob("day_*/sumo.log")):
    if int(log.parent.name[4:]) >= int(sys.argv[2]):
        found = lifts(log)
        print(log.parent.name, "lifts", sum(found.values()), "at the listed crossings", sum(n for j, n in found.items() if j in pairs),
              "at junctions with a piece under 5 m", sum(n for j, n in found.items() if short[j]))
        total += found
        days.update(set(found))
print("all", sum(total.values()), "junctions", len(total))
for j, n in total.most_common(16):
    print(f"{n:4} lifts on {days[j]} days  {j}  {kind[j][0]}  {' / '.join(sorted(names[j])[:3])}  short {short[j][:3]}")
