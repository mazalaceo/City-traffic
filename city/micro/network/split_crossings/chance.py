"""How much do the lifts of a learned morning depend on chance?  Same map, cars and routes, other SUMO seeds.  SOFTWARE TEST.

python3 chance.py NET RUN OUT FIRST LAST     every morning with two other seeds (the finished morning + 1000 and + 2000, chosen beforehand)
"""
import csv
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from learned_test import morning, settings

if __name__ == "__main__":
    net, run, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    jobs = []
    for day in range(int(sys.argv[4]), int(sys.argv[5]) + 1):
        seed, end, lift = settings(run, day)
        jobs += [(net, run / f"day_{day:03}/routes.rou.xml", out / run.name / f"chance{k}_{day}", str(int(seed) + k), end, lift)
                 for k in (1000, 2000)]
    with ProcessPoolExecutor(2) as pool:
        list(pool.map(morning, jobs))
    lifts = lambda log: len(re.findall("Teleporting vehicle", log.read_text()))
    rows = []
    for _, _, folder, seed, *_ in jobs:
        day = int(folder.name.split("_")[1])
        rows.append(dict(run=run.name, morning=day, seed=seed, lifts=lifts(folder / "sumo.log"),
                         lifts_finished_morning=lifts(run / f"day_{day:03}/sumo.log")))
        print(rows[-1])
    with open(out / f"chance_{run.name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
