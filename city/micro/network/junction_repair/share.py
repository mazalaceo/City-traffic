"""The junction test with a share of the cars. Rules: PLAN_v25p.md, last section. SOFTWARE TEST, diagnosis only.

python3 share.py RUNS OUT base          unchanged drawings at 75, 50, 25 %, stops at the first share without a lock
python3 share.py RUNS OUT trial SEEDS   repaired drawings (and missing unchanged ones) at the chosen share
RUNS = folder with PLACE/base and PLACE/trial (net.xml, cars.xml) of the full test.
"""
import json
import shutil
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

from judge import CARRY, FIRST, details
from measure import run

SHARES = (75, 50, 25)


def kept(name, share):
    """The same answer for the same car every time; a smaller share is part of a larger one."""
    return zlib.crc32(name.encode()) % 100 < share


def prepare(source, folder, share):
    if folder.exists():
        return
    folder.mkdir(parents=True)
    shutil.copy(source / "net.xml", folder)
    tree = ET.parse(source / "cars.xml")
    for car in list(tree.getroot()):
        if car.tag == "vehicle" and not kept(car.get("id"), share):
            tree.getroot().remove(car)
    tree.write(folder / "cars.xml")


def measure(folder, seeds):
    for seed in seeds:
        if not (folder / f"{seed}.json.gz").exists():
            run(folder, seed)


def base(job):
    runs, out, p = job
    for share in SHARES:
        folder = out / str(share) / str(p) / "base"
        prepare(runs / str(p) / "base", folder, share)
        measure(folder, FIRST)
        rows, _ = details(folder, FIRST)
        if not any(r["locks"] for r in rows):
            return p, share
    return p, None


def trial(job):
    runs, out, p, share, seeds = job
    for name in ("base", "trial"):
        folder = out / str(share) / str(p) / name
        prepare(runs / str(p) / name, folder, share)
        measure(folder, seeds)


if __name__ == "__main__":
    runs, out = Path(sys.argv[1]), Path(sys.argv[2])
    chosen = out / "chosen.json"
    with ProcessPoolExecutor(2) as pool:                # two simulations at a time
        if sys.argv[3] == "base":
            found = dict(pool.map(base, [(runs, out, p) for p in CARRY]))
            chosen.write_text(json.dumps(found))
            print(found)
        else:
            seeds = tuple(map(int, sys.argv[4].split(",")))
            jobs = [(runs, out, int(p), s, seeds) for p, s in json.loads(chosen.read_text()).items() if s]
            list(pool.map(trial, jobs))
