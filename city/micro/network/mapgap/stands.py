"""How long cars stood still near the junction on each map, and whether they were first in their lane. SOFTWARE TEST.

python3 stands.py SEED   (after area.py record SEED). A car stands while it is below 0.1 m/s and has moved less than
1 m since the last picture (one every 5 s). SUMO lifts a car after 300 s, so longer stands show cars it did NOT lift.
"""
import sys
from collections import Counter, defaultdict

from area import RUNS, STANDING, WORK, frames
from compare import parent
from routes import write

LIMITS = (60, 120, 180, 240, 295)


def stands(pictures):
    """[(road, seconds stood, first in its lane at the end)] for every stand of a car."""
    now, out, last_front = {}, [], {}
    for t, cars in pictures:
        front = {}
        for car, lane, pos, _ in cars:
            if pos > front.get(lane, (-1, ""))[0]:
                front[lane] = pos, car
        still = {}
        for car, lane, pos, speed in cars:
            if speed < STANDING:
                start, l0, p0 = now.get(car, (t, lane, pos))
                if l0 != lane or abs(pos - p0) >= 1:
                    start = t
                still[car] = start, lane, pos
        for car, (start, lane, pos) in now.items():
            if car not in still or still[car][0] != start:
                out.append((lane.rsplit("_", 1)[0], t - start, last_front.get(lane) == car))
        now, last_front = still, {lane: car for lane, (_, car) in front.items()}
    return out


if __name__ == "__main__":
    seed, rows, table = sys.argv[1], [], defaultdict(Counter)
    for case in RUNS:
        for road, length, first in stands(frames(WORK / f"area_{case}_s{seed}" / "fcd.xml.gz")):
            for limit in LIMITS:
                if length >= limit:
                    table[parent(road), case][limit] += 1
                    table["ALL", case][limit] += 1
                    if first:
                        table["ALL, first in lane", case][limit] += 1
    for road in sorted({r for r, _ in table}):
        rows.append(dict(road=road, **{f"{case}_{k}s": table[road, case][k] for case in RUNS for k in LIMITS}))
    write(f"stands_s{seed}.csv", rows)
    for r in sorted(rows, key=lambda r: -r["control_120s"] - r["translated_120s"])[:14]:
        print(r)
