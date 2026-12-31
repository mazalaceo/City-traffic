"""The arithmetic: can a junction, or a roundabout entry, pass the cars that want it in one hour?

Idea ("critical lanes"): two movements whose paths cross cannot go at the same time, so they must share the
hour. A lane that runs the whole hour passes at most `sat` cars (1,800 is the usual textbook figure, ASSUMED).
We find the cheapest way to share the hour. If even that needs more than one hour, NO light plan can do it.

A small optimisation problem (a "linear program") does the sharing. Its choices are:
  y[p]     the part of the hour given to phase p (a phase = a set of movements with no crossing paths);
  z[m, p]  cars of movement m that go during phase p (with drawn lane markings: per lane as well).
"""
import itertools
import math

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, vstack


def phases_of(n, crossing):
    """All largest sets of movements that can go together. crossing = set of pairs (i, j) that cannot."""
    bad = {(i, j) for i, j in crossing} | {(j, i) for i, j in crossing}
    free = [{j for j in range(n) if j != i and (i, j) not in bad} for i in range(n)]
    found = []

    def grow(chosen, can, done):                      # the Bron-Kerbosch method
        if not can and not done:
            found.append(frozenset(chosen))
            return
        pivot = max(can | done, key=lambda u: len(free[u] & can))
        for v in list(can - free[pivot]):
            grow(chosen | {v}, can & free[v], done & free[v])
            can.remove(v)
            done.add(v)

    grow(set(), set(range(n)), set())
    return found


def fewest_phases(n, phases):
    """The smallest number of phases that gives every movement a green (what lost time is charged on)."""
    everything = frozenset(range(n))
    for k in range(1, n + 1):
        if len(phases) ** k > 200000:                  # very large junction: a quick greedy count instead
            left, count = set(everything), 0
            while left:
                best = max(phases, key=lambda p: len(p & left))
                left -= best
                count += 1
            return count
        if any(frozenset().union(*c) == everything for c in itertools.combinations(phases, k)):
            return k
    return n


def lost_share(k, lost_s, cycle_s):
    """Part of each cycle in which nobody moves (only if there is more than one phase)."""
    return 0.0 if k < 2 else k * lost_s / cycle_s


class Junction:
    """movements: list of dicts {from, to, flow (cars/h), lanes (set of lane numbers drawn for this turn)}
    crossing:  pairs of movement numbers whose paths cross (merging into one road is handled by exit lanes)
    lanes_in:  {road: number of lanes}, lanes_out: {road: number of lanes}
    any_lane:  True = every lane of an approach may serve every turn (the markings can be repainted)."""

    def __init__(self, movements, crossing, lanes_in, lanes_out, any_lane=True):
        self.mov, self.crossing = movements, set(crossing)
        self.lanes_in, self.lanes_out, self.any_lane = lanes_in, lanes_out, any_lane
        self.phases = phases_of(len(movements), self.crossing)
        self.k = fewest_phases(len(movements), self.phases)

    def _build(self, sat):
        """Columns and limit rows shared by both questions. y comes first, then the z's."""
        n_p = len(self.phases)
        columns = []                                    # one z column: (movement, phase, lane or None)
        for p, phase in enumerate(self.phases):
            for m in phase:
                lanes = [None] if self.any_lane else sorted(self.mov[m]["lanes"])
                columns += [(m, p, lane) for lane in lanes]
        rows = {}                                       # limit -> (row number, {column: 1}, phase, how many lanes)
        for c, (m, p, lane) in enumerate(columns):
            move = self.mov[m]
            inside = ("in", move["from"], lane, p)      # an approach (or one of its lanes) in one phase
            outside = ("out", move["to"], p)            # the road being entered, in one phase
            width = self.lanes_in[move["from"]] if lane is None else 1
            rows.setdefault(inside, [p, width, []])[2].append(n_p + c)
            rows.setdefault(outside, [p, self.lanes_out[move["to"]], []])[2].append(n_p + c)
        r, col, val = [], [], []
        for i, (p, width, cols) in enumerate(rows.values()):
            r += [i] * (len(cols) + 1)
            col += cols + [p]
            val += [1.0] * len(cols) + [-width * sat]
        limits = coo_matrix((val, (r, col)), shape=(len(rows), n_p + len(columns)))
        per_movement = coo_matrix((np.ones(len(columns)), ([c[0] for c in columns], range(n_p, n_p + len(columns)))),
                                  shape=(len(self.mov), n_p + len(columns)))
        return n_p, columns, limits, per_movement

    def needed_time(self, sat=1800.0):
        """Hours of green needed to pass one hour's cars. Over 1 = impossible. No lost time."""
        n_p, columns, limits, per_movement = self._build(sat)
        cost = np.r_[np.ones(n_p), np.zeros(len(columns))]
        res = linprog(cost, A_ub=limits, b_ub=np.zeros(limits.shape[0]), A_eq=per_movement,
                      b_eq=[m["flow"] for m in self.mov], method="highs")
        if not res.success:
            raise RuntimeError(res.message)
        return float(res.fun)

    def most_served(self, sat=1800.0, green=1.0):
        """The most cars per hour that can be passed if `green` of the hour is usable.
        flow - this = cars that NO plan can serve."""
        n_p, columns, limits, per_movement = self._build(sat)
        cost = np.r_[np.zeros(n_p), -np.ones(len(columns))]
        total_time = coo_matrix((np.ones(n_p), ([0] * n_p, range(n_p))), shape=(1, n_p + len(columns)))
        A = vstack([limits, per_movement, total_time])
        b = np.r_[np.zeros(limits.shape[0]), [m["flow"] for m in self.mov], green]
        res = linprog(cost, A_ub=A, b_ub=b, method="highs")
        if not res.success:
            raise RuntimeError(res.message)
        return float(-res.fun)


def entry_capacity(circulating, lanes, gap_s, follow_s):
    """Cars per hour that can join a roundabout through `lanes` entry lanes while `circulating` cars per hour
    pass in front of them (the usual gap-acceptance formula: wait for a gap of `gap_s` seconds, the next car
    follows `follow_s` seconds later)."""
    return lanes * 3600.0 / follow_s * math.exp(-circulating * (gap_s - follow_s / 2) / 3600.0)
