"""Explain every 'turn-back' in a set of car routes, one rule at a time.

Turn-back = a car is on a main road and, at most 1 km later (ASSUMED), is on the same street heading the
other way.  For each one we ask, in this order, and stop at the first rule that answers:

  1. Did the route change while the car was on its way?          -> made by re-routing
  2. Is it only a bend in the road, or a tiny slip-road loop?     -> not a real turn-back
  3. Does it use a move the map says is banned?                  -> map error
  4. Would it vanish if the trip started or ended on the other side of the street?  -> start / end placement
  5. Did the car pass a junction where the turn it needed does not exist, and later come back to it?
                                                                 -> missing turn (banned on the map, or
                                                                    just not in the converted map)
  6. Is there no other way, or only a much longer one?           -> forced by the map
  7. Is turning back simply the quickest way?                    -> legal U-turn / opening / round the block
  8. (planned routes only) With the planner's traffic times, does turning back
     beat the best way that does not turn back?                              -> avoiding congestion
  otherwise                                                      -> UNEXPLAINED

Usage:
  python3 turnbacks.py --net NET --routes FILE --osm roads.json relations.json [--static static.pkl]
                       [--tripinfo tripinfo.xml] [--sample N] [--out events.csv]
FILE is a route file or a SUMO 'vehroute' output (which also lists the routes a car had earlier).
"""
import argparse
import collections
import csv
import math
import pickle
import random
import re
import sys

from roadnet import RoadNet, Restrictions, turn_backs
from uturns import OSM, verdict

WINDOW = 1000.0      # metres: how far apart the two halves of a turn-back may be (ASSUMED)
SAME_PLACE = 120.0   # metres: two junction points this close count as one big crossroads (ASSUMED)
LOOKBACK = 500.0     # metres before the turn-back where we ask "was there a better way from here?" (ASSUMED)
SHORT_LINK = 150.0   # metres: a link between the two sides of a road is at most this long (ASSUMED)
SMALL_LOOP = 100.0   # metres: a detour through a slip road or triangle is at most this long (ASSUMED)
MUCH_LONGER = 1.5    # "the other way" counts as much longer above this factor (ASSUMED)


class Explainer:
    def __init__(self, net, osm, rules, loaded=None):
        self.net, self.osm, self.rules, self.loaded = net, osm, rules, loaded
        self.added = {}                              # memory for the "add the missing turn" test

    # ---- small helpers ----------------------------------------------------------
    def time(self, route, times=None):
        return self.net.route_time(route, times)

    def metres(self, route):
        return sum(self.net.length[e] for e in route)

    def backs_on(self, route, street):
        """Does this route turn back on the given street?"""
        return any(self.net.name[route[i]] == street for i, _ in turn_backs(self.net, route, WINDOW))

    def mechanism(self, route, i, j):
        """HOW the car turned round between pieces i and j."""
        net = self.net
        for a, b in zip(route[i:j + 1], route[i + 1:j + 1]):
            if net.direction(a, b) == "t":
                return "U-turn connection " + verdict(net, self.osm, self.rules, a, b)[0]
        if j == i + 1:
            return "direct sharp turn to the other side at a junction"
        if self.metres(route[i + 1:j]) <= SHORT_LINK:
            return "through a short link between the two sides (mapped road)"
        return "round other roads"

    # ---- the rules ---------------------------------------------------------------
    def is_bend(self, route, i, j):
        net = self.net
        street = net.name[route[i]]
        return all(net.name[b] == street and net.direction(a, b).lower() not in ("l", "r", "t")
                   for a, b in zip(route[i:j], route[i + 1:j + 1]))

    def small_loop(self, route, i, j):
        """A slip road or tiny triangle: a few metres out and back, and the journey goes on the same way."""
        if self.metres(route[i:j + 1]) > SMALL_LOOP:
            return False
        before, k, gone = None, i - 1, 0.0
        while k >= 0 and gone < SMALL_LOOP + 50:
            before, gone, k = route[k], gone + self.net.length[route[k]], k - 1
        after, k, gone = None, j + 1, 0.0
        while k < len(route) and gone < SMALL_LOOP + 50:
            after, gone, k = route[k], gone + self.net.length[route[k]], k + 1
        if not before or not after:
            return False
        (x1, y1), (x2, y2) = self.net.head[before], self.net.head[after]
        return x1 * x2 + y1 * y2 > 0.7

    def banned_move(self, route, i, j):
        for a, b in zip(route[i:j], route[i + 1:j + 1]):
            if self.rules.banned(a, b, self.net.to[a]):
                return True
        return False

    def placement(self, route, i, j):
        """Would the turn-back vanish if the car had started (or finished) on the other side of the street?"""
        net = self.net
        o, d, street = route[0], route[-1], net.name[route[i]]
        ends = []
        if self.metres(route[:i + 1]) <= WINDOW:
            ends.append(("start", net.twin(o), d))
        if self.metres(route[j:]) <= WINDOW:
            ends.append(("end", o, net.twin(d)))
        metrics = [("free", None)] + ([("loaded", self.loaded)] if self.loaded else [])
        for where, s, t in ends:
            if s is None or t is None:
                continue
            for key, times in metrics:
                given = net.path(o, d, times=times, key=key)
                other = net.path(s, t, times=times, key=key)
                if given and other and self.backs_on(given[1], street) and not self.backs_on(other[1], street) \
                        and other[0] < given[0]:
                    return where
        return None

    def missing_turn(self, route, i, j):
        """The car passed a crossroads, turned back, and came back through it.
        If it could not have made that turn the first time, the missing turn explains the detour."""
        net = self.net
        first_pass, gone = [], 0.0
        for k in range(i - 1, -1, -1):
            first_pass.append(k)
            gone += net.length[route[k]]
            if gone > WINDOW:
                break
        first_pass.reverse()                       # earliest first
        gone = 0.0
        for m in range(j, len(route)):
            q = route[m]
            x, y = net.node_xy(net.frm[q])
            # where is the car heading after this point? (the next few hundred metres of its route)
            ahead, far = [], 0.0
            for e in route[m:]:
                ahead.append(e)
                far += net.length[e]
                if far > 400:
                    break
            target = next((e for e in ahead if net.length[e] > 60), q)
            for k in first_pass:                   # the FIRST time the car was at this crossroads
                px, py = net.node_xy(net.to[route[k]])
                if math.hypot(px - x, py - y) > SAME_PLACE:
                    continue
                p = next((route[n] for n in range(k, -1, -1) if net.length[route[n]] > 60), route[0])
                if net.name[p] == net.name[target] or net.name[p] == net.name[q]:
                    break                          # carrying on along the same street is not a turn
                if any(self.can_turn(p, e) for e in ahead):
                    break                          # it could have gone there straight away
                if not self.would_help(route, i, k, q):
                    break
                self.missed = (route[k], q)          # the turn that was not there
                if self.rules.banned(route[k], q, net.to[route[k]]):
                    return "banned on the map"
                return "not in the converted map"
            gone += net.length[q]
            if gone > WINDOW:
                break
        return None

    def would_help(self, route, i, k, q):
        """The test of the claim: ADD the missing turn (only in memory). Is there now a quicker way
        from before the crossroads to the destination, and does it no longer turn back?"""
        net = self.net
        back, gone = k, 0.0
        while back > 0 and gone < LOOKBACK:
            back -= 1
            gone += net.length[route[back]]
        s, d, a = route[back], route[-1], route[k]
        before = net.path(s, d)
        if (a, q) not in self.added:
            self.added[a, q] = {}
        cache = self.added[a, q]
        if (s, d) not in cache:
            net.succ[a].append(q)                    # add the turn ...
            cache[s, d] = net._dijkstra(s, d, frozenset(), net.time)
            net.succ[a].pop()                        # ... and take it away again
        after = cache[s, d]
        return after[0] < before[0] - 0.5 and not self.backs_on(after[1], net.name[route[i]])

    def can_turn(self, p, q, reach=SHORT_LINK):
        """May a car get from piece p to piece q at this crossroads (directly or over short links)?"""
        net = self.net
        todo, seen = [(p, 0.0)], {p}
        while todo:
            u, gone = todo.pop()
            for v in net.succ.get(u, []):
                if v == q:
                    return True
                if v not in seen and gone + net.length[v] <= reach:
                    seen.add(v)
                    todo.append((v, gone + net.length[v]))
        return False

    def explain(self, route, i, j, original=None, at_entry=None):
        """Return (category, mechanism) for the turn-back between route[i] and route[j]."""
        net = self.net
        a, b, d = route[i], route[j], route[-1]
        mech = self.mechanism(route, i, j)
        if original is not None:
            pairs = lambda r: {(r[x], r[y]) for x, y in turn_backs(net, r, WINDOW)}
            if (a, b) not in pairs(original):
                if at_entry is not None and (a, b) in pairs(at_entry):
                    return "re-routing: new route chosen when the car entered", mech
                return "re-routing: added while the car was on its way", mech
        if self.is_bend(route, i, j):
            return "not a turn-back: the road itself bends round", mech
        if self.small_loop(route, i, j):
            return "not a turn-back: a small loop by a slip road, the journey goes on the same way", mech
        if self.banned_move(route, i, j):
            return "map error: uses a move the map bans", mech
        where = self.placement(route, i, j)
        if where:
            return f"trip {where} is on the other side of the street", mech
        miss = self.missing_turn(route, i, j)
        if miss:
            return f"forced by map: a turn at an earlier crossroads is {miss}", mech

        # from a point a bit before the turn-back to the destination: was there a better way?
        k, gone = i, 0.0
        while k > 0 and gone < LOOKBACK:
            k -= 1
            gone += net.length[route[k]]
        s = route[k]
        rest = self.time(route[k:])
        without = net.path(s, d, banned=net.same_road_back(a) - {s, d})
        if without is None:
            return "forced by map: no other way (one-way, dead end or no opening)", mech
        if without[0] > MUCH_LONGER * rest:
            return "forced by map: the other way is much longer", mech
        best = net.path(s, d)
        if rest <= best[0] * 1.02:
            if mech == "U-turn connection KEEP":
                return "quickest way: legal U-turn supported by the map", mech
            if mech == "U-turn connection UNKNOWN":
                return "quickest way: U-turn whose legality is UNKNOWN", mech
            if mech.startswith("direct sharp"):
                return "quickest way: sharp turn at a junction, legality UNKNOWN", mech
            if mech.startswith("through a short"):
                return "quickest way: mapped link road between the two sides", mech
            return "quickest way: round other roads", mech
        if self.loaded:
            # a real comparison: with the planner's traffic times, does turning back BEAT the best way without it?
            other = net.path(s, d, banned=net.same_road_back(a) - {s, d}, times=self.loaded, key="loaded")
            if other and self.time(route[k:], self.loaded) <= other[0] * 1.02:
                return "planner avoiding congestion (turning back is quicker with its traffic times)", mech
        return "UNEXPLAINED", mech


# ---- reading route files --------------------------------------------------------
def read_routes(path):
    """Yield (car id, final route, original route or None, route at entry or None)."""
    car, routes = None, []
    for line in open(path, encoding="utf-8"):
        m = re.search(r'<vehicle id="([^"]+)"', line)
        if m:
            car, routes = m.group(1), []
        m = re.search(r'<route [^>]*edges="([^"]*)"', line)
        if m:
            on = re.search(r'replacedOnEdge="([^"]*)"', line)
            routes.append((on.group(1) if on else None, [sys.intern(e) for e in m.group(1).split()]))
        if "</vehicle>" in line and routes:
            final = routes[-1][1]
            if len(routes) == 1:
                yield car, final, None, None
            else:
                # a route replaced before the car entered has an empty replacedOnEdge
                entry = next((r for on, r in routes if on != ""), final)
                yield car, final, routes[0][1], entry
            routes = []


def driven_metres(path):
    """For unfinished cars: how far they really got (from SUMO's tripinfo)."""
    out = {}
    for line in open(path, encoding="utf-8"):
        m = re.search(r'<tripinfo id="([^"]+)".* arrival="([^"]+)".* routeLength="([^"]+)"', line)
        if m and float(m.group(2)) < 0:
            out[m.group(1)] = float(m.group(3))
    return out


def collect(net, routes_path, limits, on_way_split=True):
    """All turn-backs that were really driven (or all planned ones if there is no tripinfo)."""
    cars = with_back = 0
    events = []
    for car, final, original, entry in read_routes(routes_path):
        cars += 1
        found = turn_backs(net, final, WINDOW)
        if car in limits:
            done, pos = limits[car], []
            total = 0.0
            for e in final:
                pos.append(total)
                total += net.length[e]
            found = [(i, j) for i, j in found if pos[j] <= done]
        if found:
            with_back += 1
            keep = (final, original, entry)
            events += [(car, i, j, keep) for i, j in found]
    return cars, with_back, events


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--net", required=True)
    ap.add_argument("--routes", required=True)
    ap.add_argument("--osm", nargs=2, required=True, metavar=("ROADS", "RELATIONS"))
    ap.add_argument("--static", help="static.pkl with the planner's traffic times (planned routes only)")
    ap.add_argument("--tripinfo", help="tripinfo output, to count only turn-backs really driven")
    ap.add_argument("--sample", type=int, help="explain only this many, picked at random (seed 1)")
    ap.add_argument("--out", help="write one line per turn-back to this CSV")
    args = ap.parse_args(argv)

    net = RoadNet(args.net)
    loaded = None
    if args.static:
        with open(args.static, "rb") as f:
            s = pickle.load(f)
        loaded = dict(zip(s["ids"], (float(x) for x in s["t"])))
        loaded.update({e: net.time[e] for e in net.length if e not in loaded})
    ex = Explainer(net, OSM.load(args.osm[0]), Restrictions.load(args.osm[1]), loaded)
    cars, with_back, events = collect(net, args.routes, driven_metres(args.tripinfo) if args.tripinfo else {})
    total = len(events)
    print(f"{cars} cars; {with_back} ({100 * with_back / max(cars, 1):.1f} %) turn back; {total} turn-backs")
    if args.sample and total > args.sample:
        events = random.Random(1).sample(events, args.sample)
        print(f"explaining a random sample of {len(events)} (each share below is good to about "
              f"+-{100 * 0.98 / math.sqrt(len(events)):.0f} points)")

    cat, mech, cross, spots = (collections.Counter(), collections.Counter(), collections.Counter(),
                               collections.defaultdict(collections.Counter))
    rows = []
    for car, i, j, (final, original, entry) in events:
        ex.missed = ("", "")
        c, m = ex.explain(final, i, j, original, entry)
        if "earlier crossroads" not in c:
            ex.missed = ("", "")
        cat[c] += 1
        mech[m] += 1
        cross[c, m] += 1
        x, y = net.node_xy(net.to[final[i]])
        lon, lat = net.lonlat(x, y)
        spots[c][net.to[final[i]], round(lat, 5), round(lon, 5), net.name[final[i]]] += 1
        rows.append({"car": car, "from": final[i], "to": final[j], "category": c, "how": m,
                     "lat": round(lat, 5), "lon": round(lon, 5), "street": net.name[final[i]],
                     "missed_from": ex.missed[0], "missed_to": ex.missed[1]})

    n = max(len(rows), 1)
    print("\nWHY (turn-backs, share)")
    for c, k in cat.most_common():
        print(f"  {k:6d}  {100 * k / n:5.1f} %  {c}")
    print("HOW the car turned round")
    for m, k in mech.most_common():
        print(f"  {k:6d}  {100 * k / n:5.1f} %  {m}")
    again = collections.Counter(m for (c, m), k in cross.items() for _ in range(k) if c.startswith("re-routing"))
    if again:
        print("HOW, for the turn-backs made by re-routing only")
        for m, k in again.most_common():
            print(f"  {k:6d}  {100 * k / sum(again.values()):5.1f} %  {m}")
    print(f"turn-backs through a U-turn connection of UNKNOWN legality (any reason): "
          f"{100 * mech['U-turn connection UNKNOWN'] / n:.1f} %")
    unexplained = cat["UNEXPLAINED"]
    print(f"explained by a rule: {100 * (1 - unexplained / n):.1f} %")
    print("busiest places of each reason (turn-backs, lat, lon, street)")
    for c, k in cat.most_common(6):
        top = "; ".join(f"{v} at {s[1]},{s[2]} {s[3]}" for s, v in spots[c].most_common(3))
        print(f"  {c}: {top}")
    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["car"])
            w.writeheader()
            w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
