"""Shared facts for the fourth jam: where it is, which mornings exist, how we pick them."""
import gzip
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "jams3"))  # reuse the tools made for places 1-3
from diagnose import events, lane_node, settings  # noqa: E402

DATA = Path("/home/lane/data")
NET = DATA / "v25p/working.net.xml.gz"
SCRATCH = Path("/tmp/claude-0/s/745594638849/scratchpad/dev/jam4")

PLACE = ("cluster_1270396026_2513512815", "1241686844")  # the two junctions of the brief
OTHER_NODES = ("1245746484", "8420678184")  # same light program, counted separately
LIGHT = "joinedS_1245746484_8420678184_cluster_1270396026_2513512815"
FAMILIES = ("D_s42", "D_s7", "N_s42", "N_s7")
BAD_AT = 5  # ASSUMED: at least this many lifts makes a "bad" morning


def read_edges(net=NET):
    """Road name -> (start node, end node)."""
    edges = {}
    with gzip.open(net, "rb") as stream:
        for _, item in ET.iterparse(stream):
            if item.tag == "edge" and item.get("from"):
                edges[item.get("id")] = {"from": item.get("from"), "to": item.get("to")}
            if item.tag in ("edge", "junction", "connection", "tlLogic"):
                item.clear()
    return edges


def mornings():
    """The 60 saved mornings: id, family, day, chance run and folder."""
    result = []
    for family in FAMILIES:
        for day in range(16, 21):
            for chance in (0, 1000, 2000):
                name = f"day_{day:03}" if chance == 0 else f"chance{chance}_{day}"
                result.append(dict(id=f"{family}/{name}", family=family, day=day, chance=chance,
                                   folder=DATA / "learned" / family / name))
    return result


def lifts_at(lifts, edges, nodes=PLACE):
    """Keep the lifts whose lane belongs to one of the nodes."""
    return [e for e in lifts if lane_node(e["lane"], edges) in nodes]


def pick(rows, bad_at=BAD_AT):
    """The fixed rule of PLAN.md. rows need id, family, day, lifts, first_time."""
    order = sorted((r for r in rows if r["lifts"]),
                   key=lambda r: (r["lifts"] < bad_at, -r["lifts"], r["first_time"], r["id"]))
    bad, seen = [], set()
    for row in order:
        if (row["family"], row["day"]) not in seen and len(bad) < 3:
            bad.append(row)
            seen.add((row["family"], row["day"]))
    good, used = [], set()
    clean = [r for r in rows if not r["lifts"]]
    for b in bad:
        def closeness(g):
            same_family, same_day = g["family"] == b["family"], g["day"] == b["day"]
            return (0 if same_family and same_day else 1 if same_family else 2 if same_day else 3, g["id"])
        choices = [g for g in clean if g["id"] not in used]
        if choices:
            best = min(choices, key=closeness)
            used.add(best["id"])
            good.append(dict(best, paired=b["id"]))
    return bad, good


def window(first_lift):
    """Record from 600 s before the first lift to 300 s after it."""
    return max(0, int(first_lift) - 600), min(5399, int(first_lift) + 300)
