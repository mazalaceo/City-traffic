"""Record the cars near one junction in the whole-city run, on both maps, and find where standing queues begin.

SOFTWARE TEST. python3 area.py record SEED   then   python3 area.py read SEED
Same cars and departures; the new map gets the frozen routes translated (routes.py). ASSUMED: 900 m around the
junction, seconds 900 to 3600, one picture every 5 s, a car stands below 0.1 m/s.
"""
import gzip
import subprocess
import sys
from collections import Counter, defaultdict
from xml.etree import ElementTree as ET

from compare import parent
from routes import NEW, OLD, WORK, elements, folder, write

CENTRE = "cluster_4265853627_4265853628"
RADIUS, BEGIN, END, PERIOD, STANDING = 900, 900, 3600, 5, 0.1
RUNS = {"control": OLD, "translated": NEW}


def near(path):
    """Roads with both ends within RADIUS of the junction, as {road: (to, lanes, length)}."""
    at, roads = {}, {}
    for el in elements(path):
        if el.tag == "junction" and not el.get("id").startswith(":"):
            at[el.get("id")] = float(el.get("x")), float(el.get("y"))
        if el.tag == "edge" and el.get("to"):
            roads[el.get("id")] = (el.get("from"), el.get("to"), len(el.findall("lane")), float(el[0].get("length")))
    x, y = at[CENTRE]
    close = {k for k, (a, b) in at.items() if (a - x) ** 2 + (b - y) ** 2 < RADIUS ** 2}
    return {k: v[1:] for k, v in roads.items() if v[0] in close and v[1] in close}


def record(case, seed):
    out = WORK / f"area_{case}_s{seed}"
    out.mkdir(exist_ok=True)
    (out / "edges.txt").write_text("\n".join("edge:" + e for e in near(RUNS[case])))
    subprocess.run(["sumo", "-n", RUNS[case], "-r", folder(case, seed) / "routes.rou.xml", "--threads", "1",
                    "--seed", str(seed), "--time-to-teleport", "300", "-e", str(END), "--no-step-log",
                    "--log", out / "sumo.log", "--fcd-output", out / "fcd.xml.gz",
                    "--fcd-output.filter-edges.input-file", out / "edges.txt", "--device.fcd.begin", str(BEGIN),
                    "--device.fcd.period", str(PERIOD), "--fcd-output.attributes", "speed,pos,lane"],
                   check=True, stdout=subprocess.DEVNULL)


def frames(path):
    with gzip.open(path) as f:
        for _, el in ET.iterparse(f):
            if el.tag == "timestep":
                yield float(el.get("time")), [(v.get("id"), v.get("lane"), float(v.get("pos")), float(v.get("speed")))
                                              for v in el]
                el.clear()


def read(case, seed):
    """Per road and 5 minutes: mean number of standing cars, on whole roads of the frozen map (pieces added up)."""
    roads = near(RUNS[case])
    queue, passed, seen = defaultdict(Counter), defaultdict(set), Counter()
    for t, cars in frames(WORK / f"area_{case}_s{seed}" / "fcd.xml.gz"):
        k = int(t // 300) * 300
        seen[k] += 1
        for car, lane, _, speed in cars:
            road = lane.rsplit("_", 1)[0]
            if road in roads:
                passed[parent(road), k].add(car)
                if speed < STANDING:
                    queue[parent(road)][k] += 1
    return {(r, k): (n / seen[k], len(passed[r, k])) for r, c in queue.items() for k, n in c.items()}


if __name__ == "__main__":
    seed = sys.argv[2]
    if sys.argv[1] == "record":
        for case in RUNS:
            record(case, seed)
    else:
        both = {case: read(case, seed) for case in RUNS}
        keys = sorted(set(both["control"]) | set(both["translated"]))
        write(f"area_s{seed}.csv", [dict(road=r, second=k, **{f"{c}_{what}": round(both[c].get((r, k), (0, 0))[i], 1)
                                                             for c in RUNS for i, what in enumerate(("standing", "cars"))})
                                    for r, k in keys])
