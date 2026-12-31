"""Mark the places that locked for good in the recording that is shown in the app (city/view, recording 3).

UNVALIDATED DIAGNOSTIC SIMULATION, not real traffic. No car simulation here has taken an exam.
First: python3 run.py --bench BENCH --out OUT --seeds 44 --share 0.5 \\
                      --ubtrace corridor.json --ubtrace-from 2940 --ubtrace-seconds 1200
Then:  python3 diagnostic_clip.py corridor.json corridor-clip.json
The cars and seconds below come from the "stuck cars" lines that run.py prints for this very run (4.2, seed 44).
A circle is marked when its LAST car stops for good: its other cars stood earlier, but a circle needs all of them.
"""
import json
import sys

FIRST = "First circle: three cars inside the junction, each waiting for the next. They never move again in this run."
SECOND = "Second circle at the same junction. These cars never move again in this run."
FRONT = "The front car of this queue never moves again in this run."
LOCKED = [("v10826.1", 3417, FIRST), ("v22444.1", 3417, FIRST), ("v38206.1", 3417, FIRST),
          ("v18440.1", 3597, SECOND), ("v4963.1", 3597, SECOND), ("v79055.1", 3597, SECOND),
          ("v2660.1", 4080, FRONT), ("v80027.1", 4090, FRONT)]


def mark(trace):
    meta, cars = trace["meta"], {v["id"]: v for v in trace["vehicles"]}
    jams = []
    for car, second, why in LOCKED:
        v, at = cars[car], int(second - meta["t0"])
        k = at - v["start"]                              # one step is one second
        if any(v["v"][k:]):
            sys.exit("%s moves after second %d: this is not the run described above" % (car, second))
        jams.append(dict(second=at, x=v["x"][k] / 10, y=v["y"][k] / 10, reason=why))
    meta.update(title="Corridor 4.2 · half of the cars · 08:49–09:09", place="Corridor · Баянбүрд – Энэбиш – Эх нялхас",
                diagnostic=True, share=0.5, run_version="Corridor 4.2", jams=jams)
    return trace


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        clip = mark(json.load(f))
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(clip, f, ensure_ascii=False)
