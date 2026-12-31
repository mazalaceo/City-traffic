"""The daily loop: simulate a morning, remember, let some drivers choose again, repeat.

See README.md for the picture and the list of ASSUMED settings.
"""
import hashlib
import json
import os
import shutil
import time
import zipfile
from pathlib import Path

import numpy as np

import reroute
import simulate
from paths import Router
from roadgraph import RoadGraph

RULES_VERSION = 3

# Every setting and its default. "ASSUMED" = our choice, not measured in Ulaanbaatar.
DEFAULTS = {
    "net": None,                      # SUMO road map (required)
    "trips": None,                    # demand: trips or routes file (required)
    "seed": 42,                       # fixes all the dice
    "new_seed_each_day": True,        # SUMO's dice differ each day, so drivers don't learn one lucky morning
    "days": 30,                       # most days to simulate
    "end_s": None,                    # end of each morning; null = last departure + 1800 s (ASSUMED)
    "slice_s": 300,                   # road times are remembered per this many seconds (ASSUMED)
    "learn_weight": 0.5,              # weight of today's observation against memory (ASSUMED)
    "route_set_max": 5,               # routes each driver remembers (ASSUMED)
    "choice_rule": "threshold",       # "threshold" or "logit"
    "min_saving_share": 0.05,         # threshold rule: switch only if it saves over this share (ASSUMED) ...
    "min_saving_s": 10,               # ... and over this many seconds (ASSUMED)
    "logit_theta_s": 60,              # logit rule: spread of choices in seconds (ASSUMED)
    "reconsider_first": 0.5,          # share of drivers who think again after day 1 (ASSUMED) ...
    "reconsider_min": 0.1,            # ... falling as first/day, never below this (ASSUMED)
    "taste_spread": 0.05,             # personal taste: a road feels up to this share longer/shorter (ASSUMED)
    "uturn_penalty_s": 30,            # a turnaround feels this much worse when choosing a route (ASSUMED)
    "min_speed_ms": 0.1,              # slowest speed used for a road time (ASSUMED)
    "initial_routes": "empty_road",   # day 1: "empty_road" = fastest empty road, or "file" = routes in the demand
    "departure_time_choice": False,   # hook for later; departures are fixed
    "reroute_share": 0.0,             # share of drivers who may change route on the way (ASSUMED)
    "reroute_max_per_trip": 1,        # (ASSUMED)
    "reroute_period_s": 300,          # how often they look (ASSUMED)
    "reroute_min_saving_share": 0.1,  # (ASSUMED)
    "reroute_min_saving_s": 60,       # (ASSUMED)
    "reroute_no_turnback_m": 1000,    # never back along a street driven within this distance (ASSUMED)
    "time_to_teleport_s": 300,        # SUMO lifts a car stuck this long; -1 = never (same as the benchmark runs)
    "gap_sample": 3000,               # drivers checked each day for the quality numbers
    "stop_share": 0.05,               # stop when fewer than this share could save meaningful time (ASSUMED) ...
    "stop_days": 3,                   # ... this many days in a row ...
    "min_days": 8,                    # ... and not before this day
    "keep_raw_days": 1,               # raw SUMO outputs kept for this many latest days
}


def load_config(source):
    """Settings from a JSON file or a dict. Unknown names are an error (catches typing mistakes)."""
    base = Path.cwd()
    if not isinstance(source, dict):
        base = Path(source).resolve().parent
        source = json.loads(Path(source).read_text())
    unknown = set(source) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"unknown setting(s): {sorted(unknown)}")
    cfg = {**DEFAULTS, **source}
    for key in ("net", "trips"):
        if not cfg[key]:
            raise ValueError(f"setting '{key}' is required")
        p = Path(cfg[key])
        cfg[key] = str(p if p.is_absolute() else (base / p).resolve())
    if cfg["choice_rule"] not in ("threshold", "logit"):
        raise ValueError("choice_rule must be 'threshold' or 'logit'")
    if cfg["initial_routes"] not in ("empty_road", "file"):
        raise ValueError("initial_routes must be 'empty_road' or 'file'")
    if not 0 <= cfg["learn_weight"] <= 1:
        raise ValueError("learn_weight must be between 0 and 1")
    width = cfg["slice_s"]
    if not np.isfinite(width) or width <= 0 or round(width * 1000) / 1000 != width:
        raise ValueError("slice_s must be a positive whole number of milliseconds")
    if any(type(cfg[k]) is not int or cfg[k] < 1 for k in ("route_set_max", "gap_sample")):
        raise ValueError("route_set_max and gap_sample must be positive")
    if not 0 <= cfg["taste_spread"] <= 1 or cfg["uturn_penalty_s"] < 0:
        raise ValueError("route costs must be nonnegative")
    if cfg["departure_time_choice"]:
        raise NotImplementedError("departure-time choice is not built yet; departures are fixed")
    return cfg


def departure_time(driver, cfg):
    """Hook for later departure-time choice. Today: everyone leaves when the demand file says."""
    return driver["depart"]


def reconsider_share(day, cfg):
    """Share of drivers who think again after morning number `day`."""
    return min(1.0, max(cfg["reconsider_min"], cfg["reconsider_first"] / day))


def add_route(known, route, max_routes, keep, felt_of):
    """Put a route in a driver's memory (if new). Returns its position.

    `known` is the driver's list, `keep` the position that must not be forgotten. When the memory is full
    the route that feels slowest is forgotten."""
    for k, old in enumerate(known):
        if np.array_equal(old, route):
            return k
    known.append(route)
    if len(known) > max_routes:
        felt = felt_of(known)
        order = [k for k in np.argsort(-felt) if k != keep and k != len(known) - 1]
        if not order:                                    # memory of size 1: replace the old one
            order = [keep]
        del known[order[0]]
    return next(k for k, old in enumerate(known) if old is route)


def describe(details):
    """Show units and how well the fast route search did."""
    if not details:
        return "Search error and felt cost unknown"
    required = {"mean_current_drive_s", "mean_current_felt_s", "can_save_count", "sample_size"}
    if not required <= details.keys():
        raise ValueError("Incomplete daily measurements")
    fields = [f"current drive {details['mean_current_drive_s']:.2f} s, felt {details['mean_current_felt_s']:.2f} s",
              f"can save {details['can_save_count']}/{details['sample_size']}"]
    if "mean_drive_saving_s" in details:
        fields.append(f"mean saving drive {details['mean_drive_saving_s']:.2f} s, felt {details['mean_felt_saving_s']:.2f} s")
    for name in ("gap", "gap_today"):
        result = details.get(name + "_search", {})
        method = result.get("method", "unknown")
        label = f"{name} search {method}"
        if method == "approximate":
            label += (f", misses {result['misses']}/{result['checked']}, unresolved {result['unresolved']}, "
                      f"error mean/max {result['mean_s']}/{result['max_s']} s")
        fields.append(label)
    return " | ".join(fields)


class Learner:
    def __init__(self, cfg, out, warm_start=None):
        self.cfg = cfg
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.graph = RoadGraph(cfg["net"])
        self.map_print = hashlib.sha256(Path(cfg["net"]).read_bytes()).hexdigest()     # which map file, exactly
        with open(cfg["trips"], "rb") as trips:
            self.demand_print = hashlib.file_digest(trips, "sha256").hexdigest()
        self.vtypes, self.drivers = simulate.read_trips(cfg["trips"])
        if not self.drivers:
            raise ValueError("no drivers in the demand file")
        n = self.n = len(self.drivers)
        self.ids = [d["id"] for d in self.drivers]
        self.number = {v: i for i, v in enumerate(self.ids)}
        if len(self.number) != n:
            raise ValueError("two drivers have the same id")
        # Internal junction pieces have time data but cannot be trip endpoints.
        roads = set(self.graph.ids[:self.graph.n_road])
        missing = [d["id"] for d in self.drivers if d["origin"] not in roads or d["dest"] not in roads]
        if missing:
            raise ValueError(f"{len(missing)} drivers start or end on a road not in the map, e.g. {missing[:3]}")
        self.origin = np.array([self.graph.index[d["origin"]] for d in self.drivers])
        self.dest = np.array([self.graph.index[d["dest"]] for d in self.drivers])
        self.depart = np.array([departure_time(d, cfg) for d in self.drivers], float)
        self.begin = float(np.floor(self.depart.min()))
        self.end = float(cfg["end_s"] if cfg["end_s"] is not None else np.ceil(self.depart.max()) + 1800)
        if self.end <= self.depart.max():
            raise ValueError("end_s is before the last departure")
        duration_ms = round(self.end * 1000) - round(self.begin * 1000)
        width_ms = round(cfg["slice_s"] * 1000)
        self.n_slices = (duration_ms + width_ms - 1) // width_ms
        self.router = Router(self.graph, self.begin, cfg["slice_s"], cfg["uturn_penalty_s"], cfg["seed"])
        self.eligible = reroute.eligible_drivers(n, cfg["reroute_share"], cfg["seed"])
        self.sample = np.sort(np.random.default_rng([cfg["seed"], 1]).choice(n, min(n, cfg["gap_sample"]),
                                                                               replace=False))
        self.diagnostics = []
        if (self.out / "state.npz").exists():
            self.load(self.out / "state.npz", same_run=True)
            self.finish_save()
        else:
            self.day, self.summaries, self.good_days = 0, [], 0
            self.belief = np.tile(self.graph.free_time, (self.n_slices, 1))
            self.routes = [[] for _ in range(n)]
            self.chosen = np.full(n, -1)
            if warm_start:
                self.load(Path(warm_start) / "state.npz", same_run=False)
            self.fill_missing_routes(empty_road=not warm_start)

    # ---------------------------------------------------------------- saving and loading

    def save(self):
        """Everything needed to continue after this day, written in one go (no half-saved state)."""
        flat = np.concatenate([r for known in self.routes for r in known])
        lengths = np.array([len(r) for known in self.routes for r in known])
        meta = dict(rules_version=RULES_VERSION, diagnostics=self.diagnostics,
                    day=self.day, good_days=self.good_days, summaries=self.summaries, begin=self.begin,
                    slice_s=self.cfg["slice_s"], end=self.end, map=self.map_print, demand=self.demand_print,
                    seed=self.cfg["seed"], gap_sample=self.cfg["gap_sample"])
        tmp = self.out / "state.tmp.npz"
        arrays = dict(meta=np.array(json.dumps(meta)), edge_ids=np.array(self.graph.ids),
                      driver_ids=np.array(self.ids), belief=self.belief, flat=flat, lengths=lengths,
                      per_driver=np.array([len(k) for k in self.routes]), chosen=self.chosen)
        # Same NumPy archive, with the fastest level of lossless compression.
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for name, array in arrays.items():
                with archive.open(name + ".npy", "w", force_zip64=True) as f:
                    np.lib.format.write_array(f, array, allow_pickle=False)
        os.replace(tmp, self.out / "state.npz")
        self.finish_save()

    def finish_save(self):
        """Both steps can safely be repeated after a stop just after checkpoint replacement."""
        self.write_days()
        cutoff = self.day - self.cfg["keep_raw_days"]
        for old in self.out.glob("day_*"):
            number = old.name[4:]
            if not number.isdecimal() or old.name != f"day_{int(number):03d}":
                continue
            if 1 <= int(number) <= cutoff and old.is_dir() and not old.is_symlink():
                shutil.rmtree(old)

    def write_days(self):
        for name, rows in (("details", self.diagnostics), ("days", self.summaries)):
            tmp = self.out / f"{name}.tmp.jsonl"
            with open(tmp, "w") as f:
                for row in rows:
                    print(json.dumps(row), file=f)
            tmp.replace(self.out / f"{name}.jsonl")

    def load(self, path, same_run):
        """same_run=True: continue. False: warm start, i.e. keep the drivers' memory on a changed map."""
        with np.load(path) as z:
            meta = json.loads(str(z["meta"]))
            if meta.get("rules_version") != RULES_VERSION:
                raise ValueError("incompatible saved learning rules. Start morning 1 in a new --out without --warm-start")
            if same_run and meta["demand"] != self.demand_print:
                raise ValueError("the saved run used another demand file")
            if same_run and any(meta[k] != self.cfg[k] for k in ("seed", "gap_sample")):
                raise ValueError("the saved run used different sampling settings")
            if same_run and (self.begin != meta["begin"] or self.end != meta["end"]
                             or self.cfg["slice_s"] != meta["slice_s"]):
                raise ValueError("the saved run used another clock")
            old_ids = list(z["edge_ids"])
            drivers = list(z["driver_ids"])
            # a changed map (even only other speeds or lights) must not be continued with the old memory
            if same_run and meta.get("map") != self.map_print:
                raise ValueError("the saved run used another map file: use a new --out folder")
            if same_run and (drivers != self.ids or old_ids != self.graph.ids):
                raise ValueError("the saved run used another map or demand file")
            flat, lengths, per_driver = z["flat"], z["lengths"], z["per_driver"]
            old_chosen, old_belief = z["chosen"], z["belief"]
        starts = np.concatenate([[0], np.cumsum(lengths)])
        first = np.concatenate([[0], np.cumsum(per_driver)])
        remap = np.array([self.graph.index.get(e, -1) for e in old_ids])
        old_number = {v: i for i, v in enumerate(drivers)}
        belief = np.tile(self.graph.free_time, (self.n_slices, 1))
        rows = np.arange(self.n_slices)
        if not same_run:
            # Read the saved slice containing each new slice's start.
            offset_ms = round((self.begin - meta["begin"]) * 1000)
            rows = (offset_ms + rows * round(self.cfg["slice_s"] * 1000)) // round(meta["slice_s"] * 1000)
        rows = np.clip(rows, 0, len(old_belief) - 1)
        known = remap >= 0
        belief[:, remap[known]] = old_belief[rows][:, known]
        self.belief = belief
        self.routes = [[] for _ in range(self.n)]
        self.chosen = np.full(self.n, -1)
        for i, v in enumerate(self.ids):
            j = old_number.get(v)
            if j is None:
                continue
            for k in range(per_driver[j]):
                route = remap[flat[starts[first[j] + k]:starts[first[j] + k + 1]]]
                # on a changed map a remembered route may no longer be drivable: forget it
                if same_run or (route.min() >= 0 and self.graph.valid_route(route.tolist())
                                and route[0] == self.origin[i] and route[-1] == self.dest[i]):
                    if k == old_chosen[j]:
                        self.chosen[i] = len(self.routes[i])
                    self.routes[i].append(route)
            if not same_run and len(self.routes[i]) > self.cfg["route_set_max"]:
                # Keep the selected route first, then others in saved order.
                if self.chosen[i] >= 0:
                    current = self.routes[i].pop(self.chosen[i])
                    self.routes[i].insert(0, current)
                    self.chosen[i] = 0
                del self.routes[i][self.cfg["route_set_max"]:]
        if same_run:
            self.diagnostics = meta["diagnostics"]
            self.day, self.summaries, self.good_days = meta["day"], meta["summaries"], meta["good_days"]
        else:
            self.day, self.summaries, self.good_days = 0, [], 0

    def fill_missing_routes(self, empty_road=False):
        """Give every driver without a current route one: from the file or the fastest believed way."""
        need = np.flatnonzero(self.chosen < 0)
        if len(need) == 0:
            return
        found = {}
        if self.cfg["initial_routes"] == "file":
            for i in need:
                edges = self.drivers[i]["edges"]
                if edges and all(e in self.graph.index for e in edges):
                    route = np.array([self.graph.index[e] for e in edges])
                    if self.graph.valid_route(route.tolist()):
                        found[i] = route
        search = np.array([i for i in need if i not in found], np.int64)
        if len(search):
            # Before the first observation every slice is the same. Warm starts can differ.
            times = self.belief[:1] if empty_road else self.belief
            arcs = self.graph.arc_times(times)
            routes, _, _ = self.router.best(self.origin[search], self.dest[search], search, self.depart[search],
                                            times, arcs, self.cfg["taste_spread"])
            for i, r in zip(search, routes):
                if len(r) == 0:
                    raise ValueError(f"no way from {self.drivers[i]['origin']} to {self.drivers[i]['dest']} "
                                     f"(driver {self.ids[i]}). No trip may be dropped: fix the map or demand.")
                found[i] = r
        felt_of = lambda known: np.arange(len(known), dtype=float)
        for i, r in found.items():
            self.chosen[i] = add_route(self.routes[i], r, self.cfg["route_set_max"], -1, felt_of)

    # ---------------------------------------------------------------- one day

    def run_day(self):
        cfg, g = self.cfg, self.graph
        day = self.day + 1
        t0 = time.time()
        day_dir = self.out / f"day_{day:03d}"
        shutil.rmtree(day_dir, ignore_errors=True)
        day_dir.mkdir()
        planned = [self.routes[i][self.chosen[i]] for i in range(self.n)]
        simulate.write_routes(day_dir / "routes.rou.xml", self.vtypes, self.drivers, planned, g.ids)
        sim_seed = cfg["seed"] * 1000 + day if cfg["new_seed_each_day"] else cfg["seed"]
        cmd = simulate.sumo_command(cfg["net"], day_dir / "routes.rou.xml", day_dir, self.begin, self.end,
                                    cfg["slice_s"], sim_seed, cfg["time_to_teleport_s"])
        events = []
        if self.eligible.any():
            eligible_ids = {self.ids[i] for i in np.flatnonzero(self.eligible)}
            sumo_s, events = reroute.run_with_reroute(cmd, day_dir, cfg, g, self.router, self.belief, g.ids,
                                                      self.dest, eligible_ids, self.number, self.end)
            with open(day_dir / "reroutes.jsonl", "w") as f:
                for e in events:
                    f.write(json.dumps(e) + "\n")
        else:
            sumo_s = simulate.run_sumo(cmd, day_dir)

        trips = simulate.read_tripinfo(day_dir / "tripinfo.xml")
        driven = simulate.read_vehroutes(day_dir / "vehroute.xml", g.index)
        lost = [v for v in self.ids if v not in trips]
        if lost:
            raise RuntimeError(f"accounting error: {len(lost)} drivers missing from SUMO's output, e.g. {lost[:3]}")

        entered = np.array([trips[v][0] is not None for v in self.ids])
        start = np.array([trips[v][0] if trips[v][0] is not None else self.depart[i] for i, v in enumerate(self.ids)])
        waited = np.array([trips[v][1] for v in self.ids])
        drive = np.array([trips[v][2] for v in self.ids])
        finished = np.array([trips[v][3] for v in self.ids])

        today = simulate.read_edge_times(day_dir / "edges.xml", g, self.begin, cfg["slice_s"], self.n_slices,
                                         cfg["min_speed_ms"])
        self.belief = (1 - cfg["learn_weight"]) * self.belief + cfg["learn_weight"] * today
        arcs, today_arcs = g.arc_times(self.belief), g.arc_times(today)

        # the route each driver really drove (differs from the plan only after a change on the way)
        current = self.chosen.copy()
        rest = [None] * self.n                                   # unfinished part of unfinished trips
        rerouted = {e["vehicle"] for e in events}
        for i, v in enumerate(self.ids):
            if v in driven:
                route, passed = driven[v]
                if v in rerouted and not np.array_equal(route, planned[i]):
                    current[i] = add_route(self.routes[i], route, cfg["route_set_max"], current[i],
                                           lambda known: self.felt(known, i, start[i], arcs))
                if not finished[i] and entered[i]:
                    rest[i] = route[passed:]

        # what each driver's own route "cost" today: known exactly if finished, else at least the time so far
        experienced = np.where(finished, drive, np.nan)
        lower = [i for i in np.flatnonzero(entered & ~finished)]
        if lower:
            tails = [rest[i] if rest[i] is not None and len(rest[i]) else planned[i][-1:] for i in lower]
            remaining, _ = self.router.times(tails, lower, np.full(len(lower), self.end), self.belief, arcs, 0.0)
            experienced[lower] = drive[lower] + remaining

        quality = self.quality(current, start, drive, finished, arcs, today, today_arcs)
        switched, share, new_routes = self.choose(day, current, start, experienced, arcs)

        self.day = day
        summary = dict(
            day=day, sim_seed=sim_seed, scheduled=self.n, finished=int(finished.sum()),
            unfinished_on_road=int((entered & ~finished).sum()), never_entered=int((~entered).sum()),
            teleports=simulate.count_teleports(day_dir / "sumo.log"),
            mean_trip_min=round(float((waited + drive).mean()) / 60, 3),
            mean_trip_is_lower_bound=bool((~finished).any()),
            mean_drive_min=round(float(drive[entered].mean()) / 60, 3) if entered.any() else 0.0,
            mean_wait_outside_min=round(float(waited.mean()) / 60, 3),
            reconsider_share=round(share, 4), switched_share=round(switched / self.n, 4), new_routes=new_routes,
            routes_per_driver=round(sum(len(k) for k in self.routes) / self.n, 3),
            reroutes=len(events), **quality)
        self.diagnostics.append(dict(day=day, **self.details))
        good = self.details["can_save_count"] / self.details["sample_size"] < cfg["stop_share"]
        self.good_days = self.good_days + 1 if good else 0
        summary["converged"] = bool(self.good_days >= cfg["stop_days"] and day >= cfg["min_days"])
        summary["sumo_s"] = round(sumo_s, 1)
        summary["total_s"] = round(time.time() - t0, 1)
        self.summaries.append(summary)
        self.save()
        return summary

    def felt(self, known, driver, start, arcs):
        """Felt seconds (believed times) of each of one driver's remembered routes."""
        n = len(known)
        return self.router.times(known, np.full(n, driver), np.full(n, start), self.belief, arcs,
                                 self.cfg["taste_spread"])[1]

    def quality(self, current, start, drive, finished, arcs, today, today_arcs):
        """Could drivers still save time? Checked on a fixed sample, without personal taste."""
        cfg, s = self.cfg, self.sample
        routes = [self.routes[i][current[i]] for i in s]
        out = {}
        # A separate search objective. Removing the penalty after search could miss a faster turn.
        timer = Router(self.graph, self.router.begin, self.router.slice_s, 0, cfg["seed"])
        self.details = dict(sample_size=len(s))
        for name, E, T in (("gap", self.belief, arcs), ("gap_today", today, today_arcs)):
            cur, felt = self.router.times(routes, s, start[s], E, T, cfg["taste_spread"])
            query = self.origin[s], self.dest[s], s, start[s], E, T
            alternatives, best, _ = timer.best(*query, 0.)
            self.details[name + "_search"] = timer.check_sample(*query, best)
            save = np.maximum(cur - best, 0.0)
            out[name] = round(float(save.sum() / max(cur.sum(), 1e-9)), 5)
            if name == "gap":
                can = save > np.maximum(cfg["min_saving_s"], cfg["min_saving_share"] * cur)
                # Compare the very same alternatives in both units. Keep the current route on ties.
                _, other_felt = self.router.times(alternatives, s, start[s], E, T, cfg["taste_spread"])
                felt_change = np.where(save > 0, felt - other_felt, 0.)
                self.details.update(mean_drive_saving_s=float(save.mean()), mean_felt_saving_s=float(felt_change.mean()),
                                    can_save_count=int(can.sum()), mean_current_drive_s=float(cur.mean()),
                                    mean_current_felt_s=float(felt.mean()))
                out["can_save_share"] = round(float(can.mean()), 4)
                # the same drivers counted by the minutes they drive, and how much the typical one could save
                out["can_save_minutes_share"] = round(float(cur[can].sum() / max(cur.sum(), 1e-9)), 4)
                out["can_save_median_s"] = round(float(np.median(save[can])), 1) if can.any() else 0.0
            else:
                done = finished[s] & (drive[s] > 0)
                out["estimate_over_experienced"] = \
                    round(float(np.median(cur[done] / drive[s][done])), 3) if done.any() else None
        out["turnback_share"] = round(float(np.mean([self.graph.turns_back(r.tolist()) for r in routes])), 4)
        return out

    def choose(self, day, current, start, experienced, arcs):
        """Overnight: a share of drivers think again. Returns (how many switched, the share, new routes)."""
        cfg = self.cfg
        rng = np.random.default_rng([cfg["seed"], 2, day])
        share = reconsider_share(day, cfg)
        who = np.flatnonzero(rng.random(self.n) < share)
        self.chosen = current.copy()
        driven = {i: self.routes[i][current[i]] for i in who}     # the roads each one drove today
        new_routes = 0
        if len(who):
            query = self.origin[who], self.dest[who], who, start[who], self.belief, arcs, cfg["taste_spread"]
            found, _, _ = self.router.best(*query)
            if self.router.exact:
                # If the optimum is today's route, also consider the original proposal.
                # Today's experience may make it worth trying.
                proposals, _, _ = self.router.candidate(*query)
                for k, i in enumerate(who):
                    if np.array_equal(found[k], driven[i]):
                        found[k] = proposals[k]
            for i, route in zip(who, found):
                if len(route) == 0 or any(np.array_equal(route, old) for old in self.routes[i]):
                    continue
                new_routes += 1
                # Even with one slot, keep both candidates until the decision.
                add_route(self.routes[i], route, max(2, cfg["route_set_max"]), self.chosen[i],
                          lambda known: self.felt(known, i, start[i], arcs))
                # forgetting a route can move the others: find today's route again
                self.chosen[i] = next((j for j, r in enumerate(self.routes[i]) if r is driven[i]), 0)

            flat = [r for i in who for r in self.routes[i]]
            owner = np.array([i for i in who for _ in self.routes[i]])
            plain, felt = self.router.times(flat, owner, start[owner], self.belief, arcs, cfg["taste_spread"])
            at = 0
            for i in who:
                count = len(self.routes[i])
                cost = felt[at:at + count].copy()
                cur = self.chosen[i]
                if not np.isnan(experienced[i]):                  # own route: what was really felt today
                    cost[cur] = experienced[i] + (felt[at + cur] - plain[at + cur])
                at += count
                if cfg["choice_rule"] == "logit":
                    p = np.exp(-(cost - cost.min()) / cfg["logit_theta_s"])
                    self.chosen[i] = rng.choice(count, p=p / p.sum())
                else:
                    best = int(np.argmin(cost))
                    need = max(cfg["min_saving_s"], cfg["min_saving_share"] * cost[cur])
                    if cost[cur] - cost[best] > need:
                        self.chosen[i] = best
                if cfg["route_set_max"] == 1:
                    self.routes[i] = [self.routes[i][self.chosen[i]]]
                    self.chosen[i] = 0
        # "switched" compares the roads, not the position in the memory list
        switched = sum(1 for i in who if not np.array_equal(self.routes[i][self.chosen[i]], driven[i]))
        return switched, share, new_routes

    def run(self, days=None, log=print):
        """Simulate day after day until few can save meaningful time, or the day limit."""
        days = days or self.cfg["days"]
        while self.day < days:
            if self.summaries and self.summaries[-1]["converged"]:
                break
            s = self.run_day()
            log(f"day {s['day']:3d}: trip {s['mean_trip_min']:.2f} min, gap {s['gap']:.3f}, can save "
                f"{s['can_save_share']:.3f}, switched {s['switched_share']:.3f}, unfinished "
                f"{s['unfinished_on_road'] + s['never_entered']}, teleports {s['teleports']} ({s['total_s']} s)")
            log(describe(self.diagnostics[-1]))
        return self.summaries
