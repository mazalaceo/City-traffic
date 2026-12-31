"""Demand for the corridor: cut every trip of the frozen city scenario at the corridor boundary.

A trip that drives over corridor roads becomes one corridor car (two if it leaves and comes back),
on the same roads. It enters at:  its city departure + the time the city model says it needs to get
there. Base: the static model's LOADED travel times (with congestion). Sensitivity: empty-road times.
Both are MODEL ESTIMATES. Nothing is thrown away: totals are the same in both.

The frozen files hold one hour of departures (second 0 to 3599).
"""
import math
import pickle
import re

TIMES = {"loaded": "t", "empty": "t0"}       # names inside the static model's file


def read_trips(path):
    """(number, departure second, list of roads) for every car of the frozen scenario."""
    with open(path) as f:
        for line in f:
            m = re.search(r'<vehicle id="v(\d+)" depart="([\d.]+)".*?<route edges="([^"]*)"', line)
            if m:
                yield int(m.group(1)), float(m.group(2)), m.group(3).split()


def road_times(static_path, which):
    """{road: seconds} from the static city model (frozen benchmark file)."""
    with open(static_path, "rb") as f:
        s = pickle.load(f)
    return dict(zip(s["ids"], (float(x) for x in s[TIMES[which]])))


def cut(trips, seconds, inside, linked):
    """The corridor part(s) of each trip. seconds = {road: travel time}; inside = corridor roads;
    linked(a, b) says whether a car can drive from road a on to road b in the corridor map.
    Returns a list of dicts: id, enter (second), roads, before (travel time before entering),
    starts_here / ends_here."""
    out = []
    for number, depart, roads in trips:
        before, piece, pieces = 0.0, None, 0
        for k, road in enumerate(roads):
            if road in inside:
                if piece and linked(piece["roads"][-1], road):
                    piece["roads"].append(road)
                    piece["ends_here"] = k == len(roads) - 1
                else:
                    pieces += 1
                    piece = dict(id="v%d.%d" % (number, pieces), depart=depart, before=before,
                                 enter=depart + before, roads=[road], starts_here=k == 0,
                                 ends_here=k == len(roads) - 1)
                    out.append(piece)
            else:
                piece = None
            before += seconds[road]
    return out


def fill_time(cars, share, crossing_s, step_s=300):
    """Warm-up rule: measure only after the corridor can be full. A car that needs X seconds to reach
    the corridor cannot be there before second X, so we wait for `share` of all cars' X, then add the
    time to drive through the corridor, and round up to the next step_s."""
    needed = sorted(c["before"] for c in cars)
    x = needed[min(len(needed) - 1, int(math.ceil(share * len(needed))) - 1)]
    return int(math.ceil((x + crossing_s) / step_s) * step_s)


def window_counts(cars, start, end, sim_end):
    """How many cars enter before the measured window, inside it, after it, and after the run ends."""
    c = dict(total=len(cars), before_window=0, in_window=0, after_window=0, after_run_ends=0)
    for car in cars:
        t = car["enter"]
        if t >= sim_end:
            c["after_run_ends"] += 1
        elif t < start:
            c["before_window"] += 1
        elif t < end:
            c["in_window"] += 1
        else:
            c["after_window"] += 1
    return c
