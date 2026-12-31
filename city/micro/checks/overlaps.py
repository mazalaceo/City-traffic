"""Cars on top of each other.  SUMO reports them when run with --collision.check-junctions true."""
import collections

import runfiles
from netfile import junction_of_lane
from runfiles import Missing, result


def place_of(lane):
    """A junction if the lane is inside one, else the road."""
    return "junction " + junction_of_lane(lane) if lane.startswith(":") else "road " + lane.rsplit("_", 1)[0]


def check_overlaps(run_dir):
    try:
        path = runfiles.find(run_dir, "collisions.xml")
        used = runfiles.options_used(path)
        hits = [dict(el.attrib) for el in runfiles.rows(path, "collision")]
    except Missing as why:
        return result("overlaps", "INCONCLUSIVE", [str(why)])

    # the same two cars at the same place are one overlap, however many seconds SUMO reports it
    seen = {}
    for h in hits:
        seen.setdefault((frozenset((h["collider"], h["victim"])), place_of(h["lane"])), h)
    by_place = collections.Counter(place for _, place in seen)
    by_kind = collections.Counter(h.get("type", "?") for h in seen.values())
    data = dict(overlaps=len(seen), reports=len(hits), by_place=dict(by_place), by_kind=dict(by_kind))
    lines = [f"{len(seen)} overlapping pairs ({len(hits)} reports)"]
    if seen:
        lines += [f"  kind {kind}: {n}" for kind, n in by_kind.most_common()]
        lines += [f"  {place}: {n}" for place, n in by_place.most_common(20)]

    action = used.get("collision.action", "teleport")
    if action not in ("warn", "none"):
        lines.append(f"collision.action was '{action}': SUMO moved or removed cars, so the run itself was changed")
    if seen:
        return result("overlaps", "FAIL", lines, data)
    if used.get("collision.check-junctions") != "true" or action not in ("warn", "none"):
        lines.append("need --collision.check-junctions true --collision.action warn to say there are none")
        return result("overlaps", "INCONCLUSIVE", lines, data)
    return result("overlaps", "PASS", lines, data)
