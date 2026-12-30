#!/usr/bin/env python3
"""
TEST A ROAD PROJECT on the whole-city model.

    python3 city/test_road.py city/scenarios/example_new_bridge.json

Add --quick to try only 3 settings (fast check that your file works, NOT a result).

It runs the morning rush hour with and without your project, 20 times, each time with
different plausible settings, and reports the RANGE of answers. For every setting it asks:
  soon   the road opens, people choose new routes, but make the same trips as before
  later  driving got easier, so people also drive more ("induced demand")

Changes you can put in the "changes" list of a scenario file:
  {"type": "add_road", "points": [[lat, lon], ...], "lanes": 2, "speed": 60}      lanes are PER DIRECTION
  {"type": "lanes", "add": -1, "road": "Энх тайв", "box": [lat1, lon1, lat2, lon2]}
  {"type": "capacity", "factor": 1.15, "road": "...", "box": [...]}               e.g. better signals
  {"type": "close", "road": "...", "box": [...]}
  {"type": "car_trips", "factor": 0.9}                                            e.g. 10 % switch to bus
"road" is part of the street name as written in data/links.csv. "road" and "box" can be combined.
To get [lat, lon], right-click a place in OpenStreetMap or Google Maps.
"""
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts"))
from model import City, load, make_od, solve  # noqa: E402

ELASTICITY = 0.5     # ASSUMED: if a trip gets 10 % faster, about 5 % more people make it (later, not at once)


def apply(city, changes):
    """Make the changes to the city. Returns road pieces touched and the car-trip factor."""
    touched, cap_factor, trips = [], np.ones(len(city.length)), 1.0
    for c in changes:
        if c["type"] == "add_road":
            km = city.add_road(c["points"], c.get("lanes", 2), c.get("speed", 60), oneway=c.get("oneway", False), signals=c.get("signals", False))
            cap_factor = np.append(cap_factor, np.ones(len(city.length) - len(cap_factor)))
            print(f"  new road: {km:.2f} km, {c.get('lanes', 2)} lane(s) per direction")
            continue
        if c["type"] == "car_trips":
            trips *= c["factor"]
            continue
        if not c.get("road") and not c.get("box"):
            sys.exit(f"The change {c} needs a \"road\" name and/or a \"box\", otherwise it would hit the whole city.")
        idx = city.links_on(c.get("road"), c.get("box"))
        if len(idx) == 0:
            sys.exit(f"No road in the model matches {c}. Check the spelling in city/data/links.csv.")
        touched += idx.tolist()
        if c["type"] == "lanes":
            single = city.lanes[idx] + c["add"] < 1
            if single.any():
                print(f"  note: {single.sum()} of these pieces have too few lanes to remove one, so they stay as they are")
            city.lanes[idx] = np.where(single, city.lanes[idx], city.lanes[idx] + c["add"])
        elif c["type"] == "capacity":
            cap_factor[idx] *= c["factor"]
        elif c["type"] == "close":
            city.closed[idx] = True
            city.graph_size = None               # the routes must be worked out again
        else:
            sys.exit(f"Unknown change type: {c['type']}")
        print(f"  {c['type']}: {len(idx)} road pieces, {city.length[idx].sum() / 1000:.1f} km, on " + ", ".join(sorted({city.name[i] or '(no name)' for i in idx})[:4]))
    return touched, cap_factor, trips


def hours(od, skim):
    if (od[~np.isfinite(skim)] > 0).any():
        sys.exit("This project cuts some neighbourhoods off completely, so the results would be misleading.")
    return float((od * np.where(np.isfinite(skim), skim, 0)).sum() / 3600)


def main():
    quick = "--quick" in sys.argv
    if quick:
        sys.argv.remove("--quick")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    job = json.load(open(sys.argv[1], encoding="utf-8"))
    print(job["name"])
    before, after = City(), City()
    touched, cap_factor, trip_factor = apply(after, job["changes"])
    n0, res, gain, delays = len(before.length), [], [], []
    settings = json.load(open(HERE / "data" / "settings.json"))
    for p in settings[:3] if quick else settings:
        before.prepare(p)
        free = load(np.zeros((len(before.zone),) * 2), before.ptr, before.to, before.extra, before.t0, n0)[1]
        od = make_od(before, p, free)
        v0, t0, s0, g0 = solve(before, od, p, iters=250, target=0.0005)
        after.prepare(p)
        after.cap = after.cap * cap_factor
        od1 = od * trip_factor
        v1, t1, s1, g1 = solve(after, od1, p, iters=250, target=0.0005)
        hours(od1, s1)                           # stops here if somebody is cut off
        od2, v2, t2, s2, g2 = od1, v1, t1, s1, g1
        for _ in range(8):                       # more driving -> slower -> less driving ... until it settles
            goal = np.where(od1 > 0, od1 * (np.maximum(s2, 1) / np.maximum(s0, 1)) ** -ELASTICITY, 0)
            if np.abs(goal - od2).sum() < 0.001 * od2.sum():
                break
            od2 = np.sqrt(od2 * goal)
            v2, t2, s2, g2 = solve(after, od2, p, iters=250, target=0.0005)
        else:
            print("  warning: extra driving had not fully settled in one run, so treat 'later' with care")
        # "rule of half": people who already drove get the full time saving, new drivers on average half of it
        gain.append([float(np.where(od1 + q > 0, (od1 + q) * (s0 - s), 0).sum() / 7200) for q, s in ((od1, s1), (od2, s2))])
        res.append([hours(od, s0), hours(od1, s1), hours(od2, s2), od.sum(), od1.sum(), od2.sum(), max(g0, g1, g2)])
        delays.append([v0 * t0 / 3600, v1[:n0] * t1[:n0] / 3600])
        if len(after.length) > n0:
            res[-1].append(v1[n0:].sum())
    r = np.array([x[:7] for x in res])
    mins = r[:, :3] / r[:, 3:6] * 60
    rng = lambda a: f"{np.median(a):+.1f}  (range {a.min():+.1f} to {a.max():+.1f})"
    out = [job["name"], "", "Whole city, 08:00-09:00, minus = better", f"  today: average car trip {np.median(mins[:, 0]):.0f} min (range {mins[:, 0].min():.0f}-{mins[:, 0].max():.0f})"]
    for k, label in ((1, "soon "), (2, "later")):
        pct, d = (mins[:, k] / mins[:, 0] - 1) * 100, r[:, k] - r[:, 0]
        out.append(f"  {label}: average trip time {rng(pct)} %   total hours in traffic {rng(d)}   better in {(pct < 0).sum()} of {len(r)} runs")
    G = np.array(gain)
    out.append(f"  time saved for drivers (hours each morning rush hour): soon {rng(G[:, 0])}, later {rng(G[:, 1])}")
    out.append(f"  car trips later: {rng((r[:, 5] / r[:, 3] - 1) * 100)} %")
    if len(res[0]) > 7:
        use = np.array([x[7] for x in res])
        out.append(f"  cars on the new road, soon: {np.median(use):.0f} per hour, both directions (range {use.min():.0f}-{use.max():.0f})")
    D = np.array(delays)
    each = D[:, 1] - D[:, 0]
    change, streets = np.median(each, 0), {}
    for s in sorted(set(before.name) - {""}):              # add up each street first, then take the middle run
        streets[s] = float(np.median(each[:, [i for i in range(n0) if before.name[i] == s]].sum(1)))
    order = sorted(streets, key=streets.get)
    out += ["Streets with the most relief (hours of driving, soon)"] + [f"  {streets[s]:+7.1f}  {s}" for s in order[:5] if streets[s] < 0]
    out += ["Streets that get worse"] + [f"  {streets[s]:+7.1f}  {s}" for s in order[::-1][:5] if streets[s] > 0]
    worst = r[:, 6].max()
    out.append(f"(numerical noise in each run: up to {worst * 100:.2f} % of total time; smaller effects may be noise)")
    exam = (HERE / "results" / "exam.txt").read_text().strip()
    out += ["How far to trust this model:", *("  " + x for x in exam.splitlines())]
    print("\n".join(out[1:]))
    if quick:
        print("QUICK CHECK ONLY (3 settings): nothing saved, do not use these numbers.")
        return
    stem = pathlib.Path(sys.argv[1]).stem
    (HERE / "results" / f"{stem}.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    draw(before, after, change, touched, n0, job["name"], HERE / "results" / f"{stem}.png")


def draw(before, after, change, touched, n0, title, path):
    """Map: blue = less time spent there, red = more, black = your project."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(13, 7))
    big = max(np.percentile(np.abs(change), 99.5), 0.1)
    for i in range(n0):
        x, y = [q[1] for q in before.shape[i]], [q[0] for q in before.shape[i]]
        c = change[i] / big
        ax.plot(x, y, color="#d8d8d8" if abs(c) < .05 else ("#2166ac" if c < 0 else "#c0392b"), lw=.7 + 3.5 * min(abs(c), 1) * (abs(c) >= .05), zorder=1 + (abs(c) >= .05))
    for i in list(range(n0, len(after.length))) + touched:
        ax.plot([q[1] for q in after.shape[i]], [q[0] for q in after.shape[i]], color="black", lw=2.5 if i >= n0 else 1, zorder=4)
    ax.set_xlim(106.75, 107.03); ax.set_ylim(47.85, 47.975); ax.set_aspect(1 / np.cos(np.radians(47.92)))
    ax.set_title(f"{title}\nblue = less driving time there, red = more, black = the project (model estimate, 08:00-09:00)", fontsize=11, loc="left")
    ax.text(0, -.02, "Map data © OpenStreetMap contributors", transform=ax.transAxes, fontsize=8, va="top"); ax.set_xticks([]); ax.set_yticks([])
    fig.savefig(path, dpi=130, bbox_inches="tight")
    print("map saved:", path)


if __name__ == "__main__":
    main()
