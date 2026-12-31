"""Run a fixed number of mornings (the stop rule is reported but does not stop). Usage: drive.py ARM DAYS"""
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/user/City-traffic/city/micro/learn")
from learning import Learner, load_config     # noqa: E402

arm, days = sys.argv[1], int(sys.argv[2])
out = Path(__file__).resolve().parent / arm
t = time.time()
learner = Learner(load_config(out.parent / f"{arm}.json"), out)
print(f"set up in {time.time() - t:.0f} s: {learner.graph.n_road} roads, {learner.n} drivers", flush=True)
while learner.day < days:
    s = learner.run_day()
    if s["day"] == 1:                         # keep the first morning (empty-road routes) for the report
        shutil.copytree(out / "day_001", out / "first_morning")
    print(f"day {s['day']:3d}: teleports {s['teleports']}, finished {s['finished']}, on road "
          f"{s['unfinished_on_road']}, never in {s['never_entered']}, trip {s['mean_trip_min']:.2f} min, gap "
          f"{s['gap']:.3f}, can save {s['can_save_share']:.3f}, sumo {s['sumo_s']} s, total {s['total_s']} s", flush=True)
