"""After a first conversion: three declared fixes, after which the map is converted again.

1. Benchmark junctions on a short main road keep the SHAPE they have in the benchmark, so a new street
   joining there does not make the junction grow and eat the road beside it.
2. A new main-road scrap under 5 m: the junctions at its two ends become ONE junction.  Never two
   junctions with lights, never on a bridge or in a tunnel, never wider than 40 m.
2b. The same rule for small streets: a small-street piece under 5 m is taken into one junction.  A junction
   on a main road (or one that keeps its benchmark shape) is left alone, so main roads do not change.
3. A forced lane change on a short road that the benchmark does not have: the car is allowed to drift
   into the lane it needs while it crosses the junction before (one more lane path on a turn that is
   already there; no new turn).
All limits are ASSUMED.
"""
import collections
import math
import re

from common import KX, KY       # also finds the checks and SUMO's own tools
import gates
import netfile
import shortlanes
from gates import SCRAP, car_edges, is_main

KEEP_SHAPE_UNDER = 30.0      # metres: a benchmark main road this short makes its junctions keep their shape (ASSUMED)
WIDEST_JOIN = 40.0           # metres: the most two points of one new junction may be apart (ASSUMED)
NUMBERS = re.compile(r"(?<![#\d])\d{2,}")        # the map point numbers inside a junction's name


class Before:
    """What the benchmark already has: its scraps and its forced lane changes, by place."""
    def __init__(self, bench, bench_path):
        self.old_junctions = {n.getID() for n in bench.getNodes()}
        self.scraps = gates.short_in_benchmark(bench, gates.SCRAP)
        self.forced = gates.forced_places(bench, gates.forced_changes(bench_path))


def shapes(bench):
    """{junction: its outline in longitude,latitude} for benchmark junctions on a short main road."""
    keep = {n.getID(): n for e in car_edges(bench) if is_main(e) and e.getLength() < KEEP_SHAPE_UNDER
            for n in (e.getFromNode(), e.getToNode()) if "Added" not in n.getID()}    # the converter's own
    return {i: " ".join("%.7f,%.7f" % bench.convertXY2LonLat(*p[:2]) for p in n.getShape())
            for i, n in sorted(keep.items()) if len(n.getShape()) > 2}


def members(junction, groups):
    """The map points a junction was made from."""
    if not junction.startswith("cluster"):
        return {junction}
    some = set(NUMBERS.findall(junction))
    return next((set(g) for g in groups if some <= set(g)), some)


def small_scraps(net):
    """Small-street pieces under 5 m (the benchmark has no small streets, so all of them are new)."""
    return sorted(e.getID() for e in car_edges(net) if not is_main(e) and e.getLength() < SCRAP)


def scrap_joins(net, before, groups, pos, off_ground, leave, pieces=None):
    """Which junctions to make one, to get rid of new main-road scraps (or of the road `pieces` given).
    groups = lists of points already joined; pos = {point: (lon, lat)}; off_ground = road numbers that are
    bridges or tunnels; leave = points not to touch.  Returns ([(set of points, has a light)], why not)."""
    old = before.old_junctions
    sets, lit_of, skipped = {}, {}, collections.Counter()      # set number -> points / has a light
    where = {}                                                  # point -> set number
    if pieces is None:
        pieces = gates.new_scraps_than(net, before.scraps)
    for e in [net.getEdge(name) for name in pieces]:
        a, b = e.getFromNode(), e.getToNode()
        way = e.getID().lstrip("-").split("#")[0]
        lit = [n.getType().startswith("traffic_light") for n in (a, b)]
        ma, mb = members(a.getID(), groups), members(b.getID(), groups)
        found = {where[p] for p in ma | mb if p in where}
        together = ma | mb | {p for k in found for p in sets[k]}
        lights = [lit_of[k] for k in found] + [x for x, m in zip(lit, (ma, mb)) if not any(p in where for p in m)]
        if a.getID() in old and b.getID() in old:
            skipped["both ends are benchmark junctions"] += 1
        elif sum(lights) > 1:
            skipped["two junctions with lights"] += 1
        elif way in off_ground:
            skipped["bridge or tunnel"] += 1
        elif together & leave or any(p not in pos for p in together):
            skipped["junction that cannot be changed"] += 1
        elif max(math.hypot((pos[p][0] - pos[q][0]) * KX, (pos[p][1] - pos[q][1]) * KY)
                 for p in together for q in together) > WIDEST_JOIN:
            skipped["would make a junction wider than 40 m"] += 1
        else:
            new = min(found, default=len(where))
            for k in found - {new}:
                del sets[k], lit_of[k]
            sets[new], lit_of[new] = together, any(lights)
            where.update(dict.fromkeys(together, new))
    return [(sets[k], lit_of[k]) for k in sorted(sets)], dict(skipped)


def connections_of(net):
    """{road: {(next road, lane, lane)}} as the map has them now."""
    out = collections.defaultdict(set)
    for k in net.links:
        if not k["crossing"] and not k["frm"].startswith(":"):
            out[k["frm"]].add((k["to"], net.lanes[k["from_lane"]]["index"], net.lanes[k["to_lane"]]["index"]))
    return out


def paths_to_add(turns, roads):
    """The lane paths that let a car cross the short roads roads[1:-1] without changing lane.
    turns = {(road, next road): [(lane, lane)]}.  Works backwards from where it must leave."""
    add = []
    good = {a for a, _ in turns[(roads[-2], roads[-1])]}            # lanes of the last short road that lead on
    for i in range(len(roads) - 2, 0, -1):
        have = turns[(roads[i - 1], roads[i])]
        if not any(b in good for _, b in have):
            a, b, target = min(((a, b, t) for a, b in have for t in sorted(good)), key=lambda x: abs(x[1] - x[2]))
            add.append((roads[i - 1], roads[i], a, target))
            have = have + [(a, target)]
        good = {a for a, b in have if b in good}
    return add


def lane_paths(net_path, net, before):
    """New forced lane changes and the lane paths that remove them.
    Returns ({road: all its connections, with the new paths}, movements found, movements left as they are)."""
    plain = netfile.Net(net_path)
    closed = shortlanes.car_lanes(net_path)
    turns = shortlanes.turns_of(plain, closed)
    new = [f for f in shortlanes.find(plain, closed) if not gates.forced_before(net, f, before.forced)]
    have, out, left = connections_of(plain), {}, 0
    for f in sorted(new, key=lambda f: f["roads"]):
        add = paths_to_add(turns, f["roads"])
        if any("Added" in a or "Added" in b for a, b, _, _ in add):     # the converter's ramp pieces: names
            left += 1                                                   # that do not exist when it reads ours
            continue
        for a, b, lane_a, lane_b in add:
            out.setdefault(a, set(have[a])).add((b, lane_a, lane_b))
            turns[(a, b)] = turns[(a, b)] + [(lane_a, lane_b)]
    return out, len(new), left


def write_connections(path, connections):
    """The converter's instruction file for lane paths.  A road that is listed gets ALL its paths here."""
    with open(path, "w", encoding="utf-8") as f:
        f.write("<connections>\n" + "".join(
            f'<connection from="{a}" to="{b}" fromLane="{i}" toLane="{j}"/>\n'
            for a in sorted(connections) for b, i, j in sorted(connections[a])) + "</connections>\n")
