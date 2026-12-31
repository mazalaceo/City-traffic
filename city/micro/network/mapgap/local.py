"""Run the small SOFTWARE TESTS serially, record every shared verdict."""
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from compare import inside, parent
from cuts import CASES, edges
from routes import WORK, cars, write

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "checks"))
import run_checks
import runfiles

SEEDS = (42, 43, 44)


def long_stops(frames, roads, target):
    nodes = {e.get("to") for k, e in roads.items() if parent(k) == target}
    waiting, stopped, here = {}, {}, {}
    for t, frame in frames:
        still = {}
        for vid, car in frame.items():
            if car["speed"] >= .1:
                continue
            lane = car["lane"]
            start, prev = waiting.get(vid, (t, lane))
            if prev != lane:
                start = t
            still[vid] = start, lane
            if t - start < 300:
                continue
            stopped.setdefault(vid, (start, lane))
            edge = lane.rsplit("_", 1)[0]
            if parent(edge) == target or inside(edge) in nodes:
                here.setdefault(vid, (start, lane))
        waiting = still
    return stopped, here


def simulate(directory, version, seed, net, routes):
    folder = directory / f"{version}{seed}"
    cmd = ["sumo", "--threads", "1", *runfiles.sumo_options(folder, net, [routes], seed, 5400)]
    with open(directory / f"{version}{seed}.log", "w") as f:
        subprocess.run(cmd, stdout=f, stderr=f, check=True, timeout=1190)
    return str(folder)


def experiment(label, version, replay):
    directory = WORK / label
    net = directory / f"{version}.net.xml"
    routes = directory / f"{version}.rou.xml"
    paths = cars(routes)
    frozen = cars(directory / "frozen.rou.xml")
    assert list(paths) == list(frozen)
    for v, (t, path) in paths.items():
        normalized = [parent(p) for p in path if "~" not in p]
        assert (t, normalized) == frozen[v]
    root = ET.parse(net).getroot()
    nodes = {j.get("id") for j in root.findall("junction") if j.get("type") not in ("internal", "dead_end")}
    folders = []
    for seed in SEEDS:
        if replay:
            folders.append(str(directory / f"{version}{seed}"))
        else:
            folders.append(simulate(directory, version, seed, net, routes))
    results = run_checks.run_all(net, [str(routes)], folders, junctions=nodes)
    with open(directory / f"{version}.checks", "w") as f:
        for r in results:
            print(r["check"], r["status"], *r["lines"], sep="\n", file=f)
    rows = []
    for seed, d in zip(SEEDS, folders):
        steps = runfiles.summary(d)
        assert steps[-1]["time"] == 5399 and steps[-1]["teleports"] == 0
        stops, here = long_stops(runfiles.checked_frames(d, steps, 1), edges(root), CASES[label][1])
        row = dict(area=label, version=version, seed=seed, scheduled=len(paths),
                   outside=int(steps[-1]["waiting"]), running=int(steps[-1]["running"]),
                   long_stops=len(stops), target=len(here),
                   first=min(((t, v, l) for v, (t, l) in here.items()), default=""),
                   overall=run_checks.overall(results))
        for r in results:
            name, _, path = r["check"].partition(" [")
            if not path or path == d + "]":
                row[name] = r["status"]
        rows.append(row)
    print(label, version, "long", [r["long_stops"] for r in rows],
          "target", [r["target"] for r in rows], run_checks.overall(results), flush=True)
    return rows


if __name__ == "__main__":
    rows = []
    for label in CASES:
        for version in ("frozen", "new", "restored"):
            rows.extend(experiment(label, version, "--read" in sys.argv))
            write("local.csv", rows)
