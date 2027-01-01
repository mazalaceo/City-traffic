"""Copy ONLY the crossings from a drawing into the untouched map.  SOFTWARE TEST.

python3 patch.py --net working.net.xml.gz --drawings FOLDER --routes routes.rou.xml --out FOLDER

Rebuilding the whole city moves things far from any crossing.  So the untouched file is cut into its
elements as TEXT, and only these are taken from the drawing: the junctions of the pairs (with their
requests and inner roads), the turns from their incoming roads and inside them, and the crossing END of
the roads that touch them.  The removed pieces are dropped.  Everything else is written back as it was.
"""
import argparse
import collections
import gzip
import json
import math
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import drawings
from cuts import read, require, write
import learned_test
import median

KINDS = ("joined", "closed")
ORDER = ("inner road", "road", "junction", "internal junction", "turn from a road", "inner turn")  # as in a file
TINY = 0.1          # m: a shape point this close to the new end is dropped (ASSUMED)
STUB = 1.0          # m: netconvert draws a road with no room left as a stub shorter than this (ASSUMED)


# ---- the file as text ----------------------------------------------------------------------------

def opened(path, mode="rt"):
    return (gzip.open if str(path).endswith(".gz") else open)(path, mode, encoding="utf-8")


def attrs(text):
    """The attributes on the first line of an element."""
    return dict(re.findall(r'([\w:.]+)="([^"]*)"', text.split("\n", 1)[0]))


def load(path):
    """(header, [(tag, text)]): every top element of a map, exactly as written in the file."""
    head, parts = [], []
    with opened(path) as f:
        for line in f:
            head.append(line)
            if line.startswith("<net "):
                break
        for line in f:
            tag = ""
            if line.startswith("    <") and not line.startswith(("    </", "    <!")):
                tag = re.match(r"\s*<([\w]+)", line).group(1)
                end = f"</{tag}>"
                if not line.rstrip().endswith(("/>", end)):
                    block = [line]
                    for more in f:
                        block.append(more)
                        if more.startswith("    " + end):
                            break
                    line = "".join(block)
            parts.append((tag, line))
    return "".join(head), parts


def key(tag, text):
    """What makes an element the same element in two files."""
    a = attrs(text)
    if tag == "connection":
        return tag, a["from"], a["to"], a["fromLane"], a["toLane"]
    if tag in ("edge", "junction", "type"):
        return tag, a["id"]
    if tag == "tlLogic":
        return tag, a["id"], a["programID"]
    return "other", text


def content(text):
    """An element without its layout: tags, attributes and children."""
    def plain(e):
        return e.tag, sorted(e.attrib.items()), [plain(c) for c in e]
    return plain(ET.fromstring(text.strip()))


def group(k):
    """What is replaced together: all turns leaving one road (their order counts), else the element itself."""
    return k[:2] if k[0] == "connection" else k


class Map:
    def __init__(self, path):
        self.head, self.parts = load(path)
        self.keys = [key(tag, text) for tag, text in self.parts]
        self.text = {k: text for k, (_, text) in zip(self.keys, self.parts)}
        self.roads, self.nodes = {}, {}                  # road: (from, to); junction: "x,y"
        for tag, text in self.parts:
            if tag == "edge" and 'function="' not in text.split("\n", 1)[0]:
                a = attrs(text)
                self.roads[a["id"]] = (a["from"], a["to"])
            elif tag == "junction":
                a = attrs(text)
                self.nodes[a["id"]] = f"{a['x']},{a['y']}"

    def place(self, k, text):
        """(sort, junction) an element belongs to; the junction of a road is None."""
        first = text.split("\n", 1)[0]
        if k[0] == "edge":
            if 'function="' in first:
                return "inner road", k[1][1:].rsplit("_", 1)[0]
            return "road", None
        if k[0] == "junction":
            if k[1].startswith(":"):
                return "internal junction", k[1][1:].rsplit("_", 2)[0]
            return "junction", k[1]
        if k[0] == "connection":
            if k[1].startswith(":"):
                return "inner turn", k[1][1:].rsplit("_", 1)[0]
            return "turn from a road", self.roads[k[1]][1]
        return k[0], None


# ---- which pairs can be patched --------------------------------------------------------------------

def patchable(city, pairs):
    """(pairs to patch, pairs left out).  A pair named in a roundabout record would change that record too."""
    ok, out = [], []
    rounds = [attrs(text) for tag, text in city.parts if tag == "roundabout"]
    for r in pairs:
        nodes, pieces = {r["junction_a"], r["junction_b"]}, set(r["pieces"].split())
        named = any(nodes & set(a["nodes"].split()) or pieces & set(a["edges"].split()) for a in rounds)
        (out if named else ok).append(r)
    return ok, out


# ---- the crossing end of a road --------------------------------------------------------------------

def xy(point):
    return tuple(float(v) for v in point.split(",")[:2])


def along(line, point):
    """(distance along the line, distance beside it) of the nearest place; the last stretch runs on."""
    best, done = (math.inf, 0.0), 0.0
    for i, (p, q) in enumerate(zip(line, line[1:])):
        length = math.dist(p, q)
        if length:
            t = ((point[0] - p[0]) * (q[0] - p[0]) + (point[1] - p[1]) * (q[1] - p[1])) / length ** 2
            t = max(t, 0.0) if i == len(line) - 2 else min(max(t, 0.0), 1.0)
            near = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
            best = min(best, (math.dist(near, point), done + t * length))
        done += length
    return best[1], best[0]


def length_of(points):
    return sum(math.dist(xy(p), xy(q)) for p, q in zip(points, points[1:]))


def first_metres(points, metres):
    """The beginning of a line, `metres` long (the whole line if it is not longer)."""
    if length_of(points) <= metres + 0.02:
        return points
    done = 0.0
    for i, (p, q) in enumerate(zip(points, points[1:])):
        step = math.dist(xy(p), xy(q))
        if done + step >= metres:
            t = (metres - done) / step
            (x, y), (u, v) = xy(p), xy(q)
            return points[:i + 1] + [f"{x + t * (u - x):.2f},{y + t * (v - y):.2f}"]
        done += step


def move_end(old, drawn):
    """`old` (far end first) cut short, or drawn on, so that it ends where `drawn` ends."""
    end = drawn[-1]
    if end == old[-1]:
        return old, 0.0
    line = [xy(p) for p in old]
    s, beside = along(line, xy(end))
    if s <= TINY:                                        # no room left: a stub, and the far end stays
        require(length_of(drawn) <= STUB, "a road cannot be cut: the new end lies behind its far end")
        return first_metres(old, length_of(drawn)), 0.0
    total = length_of(old)
    if s <= total:
        keep = [p for i, p in enumerate(old) if i == 0 or length_of(old[:i + 1]) < s - TINY]
    else:
        more = [p for p in drawn[:-1] if along(line, xy(p))[0] > total + TINY]
        keep = old + more
        if not more and len(old) > 1 and along([line[-2], xy(end)], line[-1])[1] < 0.05:
            keep = old[:-1]                              # the old end point sits on the straight line
    return keep + [end], beside


def set_attr(line, name, value):
    if f' {name}="' in line:
        return re.sub(rf' {name}="[^"]*"', f' {name}="{value}"', line, count=1)
    return re.sub(r"\s*(/?>\s*)$", rf' {name}="{value}"\1', line, count=1)


def road(city, drawing, name, at_start, at_end):
    """The untouched road with only its crossing end(s) taken from the drawing."""
    old, new = city.text["edge", name].split("\n"), drawing.text["edge", name].split("\n")
    lanes = {attrs(l)["id"]: attrs(l) for l in new if l.strip().startswith("<lane ")}
    mine = [(i, attrs(l)) for i, l in enumerate(old) if l.strip().startswith("<lane ")]
    require([a["id"] for _, a in mine] == list(lanes), f"{name}: other lanes in the drawing")

    def ends(points, drawn):
        beside = 0.0
        if at_end:
            points, beside = move_end(points, drawn)
        if at_start:
            points, other = move_end(points[::-1], drawn[::-1])
            points, beside = points[::-1], max(beside, other)
        return points, beside

    shapes, change, side = {}, [], 0.0
    for i, a in mine:
        d = lanes[a["id"]]
        require(all(a.get(k) == d.get(k) for k in ("speed", "allow", "disallow")),
                f"{name}: the drawing changes speed or who may use a lane")
        points, beside = ends(a["shape"].split(), d["shape"].split())
        shapes[i] = points
        change.append(length_of(points) - length_of(a["shape"].split()))
        side = max(side, beside)
    delta = sum(change) / len(change)                    # all lanes of a road share one length
    moved = any(shapes[i] != a["shape"].split() for i, a in mine)
    for i, a in mine:
        if shapes[i] != a["shape"].split():
            old[i] = set_attr(old[i], "shape", " ".join(shapes[i]))
        if moved:                                        # also a lane whose own line did not move
            old[i] = set_attr(old[i], "length", f"{max(float(a['length']) + delta, 0.1):.2f}")
    # the road's own line and the names of the junctions it ends at
    first, drawn_first = old[0], new[0]
    a, d = attrs(first), attrs(drawn_first)
    if at_start:
        first = set_attr(first, "from", d["from"])
    if at_end:
        first = set_attr(first, "to", d["to"])
    if "shape" in a or "shape" in d:                     # the reference line: only its end point moves
        mine_line = a["shape"].split() if "shape" in a else [city.nodes[a["from"]], city.nodes[a["to"]]]
        drawn_line = d["shape"].split() if "shape" in d else [drawing.nodes[d["from"]], drawing.nodes[d["to"]]]
        points = list(mine_line)
        if at_start:
            points[0] = drawn_line[0]
        if at_end:
            points[-1] = drawn_line[-1]
        if points != mine_line:
            first = set_attr(first, "shape", " ".join(points))
    old[0] = first
    return "\n".join(old), side


# ---- the patch -------------------------------------------------------------------------------------

def patch(city, drawing, pairs, out):
    """Write OUT: the untouched map `city` with the crossings of `pairs` as in `drawing` (both Map)."""
    here = {r[k] for r in pairs for k in ("junction_a", "junction_b")}
    pieces = drawings.pieces_of(pairs)
    becomes = {}                                         # old junction: its name in the drawing
    for name, (a, b) in city.roads.items():
        if name in drawing.roads:
            for node, other in zip((a, b), drawing.roads[name]):
                if node in here:
                    require(becomes.setdefault(node, other) == other, f"junction {node} became two")
    require(set(becomes) == here, f"no road left at junction(s) {sorted(here - set(becomes))}")
    there = set(becomes.values())

    new, sorts = collections.defaultdict(list), {}      # group: the drawing's elements, in its order
    for k, (_, text) in zip(drawing.keys, drawing.parts):
        sort, junction = drawing.place(k, text)
        if junction in there:
            require(' tl="' not in text, f"a light controls a turn at {junction}")
            old = city.text.get(k)                       # the same content: keep the untouched text
            new[group(k)].append(old if old is not None and content(old) == content(text) else text)
            sorts[group(k)] = sort

    result, placed, side, last = [], set(), {}, {}
    for k, (_, text) in zip(city.keys, city.parts):
        sort, junction = city.place(k, text)
        if junction in here:                             # replaced where it stands, or dropped
            if group(k) in new and group(k) not in placed:
                result += new[group(k)]
                placed.add(group(k))
        elif sort == "road" and k[1] in pieces:
            continue
        elif sort == "road" and set(city.roads[k[1]]) & here:
            require(k[1] in drawing.roads, f"the drawing has no road {k[1]}")
            a, b = city.roads[k[1]]
            text, side[k[1]] = road(city, drawing, k[1], a in here, b in here)
            result.append(text)
        else:
            result.append(text)
        last[sort] = len(result)
    more = collections.defaultdict(list)                 # elements the untouched map did not have
    for g, elements in new.items():
        if g not in placed:
            more[sorts[g]] += elements
    insert = []
    for i, sort in enumerate(ORDER):
        if more[sort]:                                   # after the last one of its sort, or the sort before
            near = [x for x in ORDER[:i + 1] if x in last]
            require(near, f"nowhere to put: {sort}")
            insert.append((last[near[-1]], i, more[sort]))
    for at, _, elements in sorted(insert, reverse=True):  # from the end of the file, so places stay right
        result[at:at] = elements
    with opened(out, "wt") as f:
        f.write(city.head)
        f.writelines(t if t.endswith("\n") else t + "\n" for t in result)
    return side


# ---- the check -------------------------------------------------------------------------------------

def bare(city, text, start, end):
    """A road without the things a patch may change at its crossing end."""
    e = ET.fromstring(text)
    # the reference line (node to node if the file writes none), minus the end point(s) at the crossing
    line = e.get("shape", "").split() or [city.nodes[e.get("from")], city.nodes[e.get("to")]]
    e.set("rest of line", " ".join(line[int(start):len(line) - int(end)]))
    for lane in e.findall("lane"):
        points = lane.get("shape").split()
        lane.set("far", "" if start and end else points[-1] if start else points[0])    # the far end stays
        del lane.attrib["shape"], lane.attrib["length"]
    for name, changed in (("from", start), ("to", end)):
        if changed:
            del e.attrib[name]
    e.attrib.pop("shape", None)
    return ET.tostring(e)


def check(untouched, patched, pairs):
    """Compare two files element by element.  Returns (count of allowed changes, everything else that differs)."""
    old, new = Map(untouched), Map(patched)
    here = {r[k] for r in pairs for k in ("junction_a", "junction_b")}
    pieces = drawings.pieces_of(pairs)
    here_new = here | {j for j in new.nodes if j.startswith(median.NEW) and j not in old.nodes}
    changed, wrong = collections.Counter(), []
    if old.head != new.head:
        wrong.append("header differs")
    for k in list(old.text) + [k for k in new.text if k not in old.text]:
        a, b = old.text.get(k), new.text.get(k)
        if a is not None and b is not None and a.rstrip("\n") == b.rstrip("\n"):
            continue
        what = "removed" if b is None else "added" if a is None else "changed"
        sort, junction = old.place(k, a) if a is not None else new.place(k, b)
        allowed = junction in (here if a is not None else here_new)
        if a is not None and b is not None and junction is not None:
            allowed = allowed and new.place(k, b)[1] in here_new
        if sort == "road":
            ends = old.roads.get(k[1], ())
            if k[1] in pieces and b is None:
                sort, allowed = "piece of road", True
            elif a is not None and b is not None and set(ends) & here:
                start, end = ends[0] in here, ends[1] in here
                sort, allowed = "road touching a crossing", bare(old, a, start, end) == bare(new, b, start, end)
                if len(set(re.findall(r' length="([^"]*)"', b))) > 1:
                    wrong.append(f"lanes of road {k[1]} differ in length")
        if allowed:
            changed[sort, what] += 1
        else:
            wrong.append(f"{what}: {' '.join(k)[:150]}")
    # what stayed the same must also stay in the same order (turns of a lane are counted in file order)
    same = {k for k in old.text if k in new.text and old.text[k].rstrip("\n") == new.text[k].rstrip("\n")}
    if [k for k in old.keys if k in same] != [k for k in new.keys if k in same]:
        wrong.append("order of unchanged elements differs")
    # nothing may point at something that is gone
    lanes = {m for tag, text in new.parts if tag == "edge" for m in re.findall(r'<lane id="([^"]*)"', text)}
    for k, (tag, text) in zip(new.keys, new.parts):
        a = attrs(text) if tag else {}
        named = a.get("incLanes", "").split() + a.get("intLanes", "").split() + ([a["via"]] if "via" in a else [])
        if tag == "connection":
            named += [f"{a['from']}_{a['fromLane']}", f"{a['to']}_{a['toLane']}"]
        gone = [n for n in named if n not in lanes and not (tag == "junction" and n.startswith(":") and n in new.nodes)]
        if gone:
            wrong.append(f"{' '.join(k)[:80]} names missing lanes {gone[:3]}")
        if tag == "roundabout" and (set(a["nodes"].split()) - set(new.nodes) or set(a["edges"].split()) - set(new.roads)):
            wrong.append(f"roundabout names something missing: {a['nodes']}")
    return changed, wrong


def other_lengths(patched, drawing):
    """Roads whose patched length is more than 0.5 m from the drawing's: [(difference, road, ours, theirs)]."""
    new = Map(patched)
    out = []
    for name, ends in drawing.roads.items():
        k = ("edge", name)
        if name not in new.roads or not set(ends) & drawing.here:
            continue
        ours, theirs = (float(re.search(r' length="([^"]*)"', m.text[k]).group(1)) for m in (new, drawing))
        if abs(ours - theirs) > 0.5:
            out.append((round(abs(ours - theirs), 2), name, ours, theirs))
    return sorted(out, reverse=True)


def crossing_facts(path, junctions):
    """At the named junctions: gaps between lane ends (m) and turns faster than both roads they join."""
    city = Map(path)
    lanes, turns, inner = {}, [], {}
    for tag, text in city.parts:
        if tag == "edge":
            for line in text.split("\n"):
                if line.strip().startswith("<lane "):
                    a = attrs(line)
                    lanes[a["id"]] = (a["shape"].split(), float(a["speed"]))
        elif tag == "connection":
            a = attrs(text)
            if a["from"].startswith(":"):
                inner[f"{a['from']}_{a['fromLane']}"] = a.get("via")
            elif city.roads[a["from"]][1] in junctions:
                turns.append(a)
    gaps, fast = [], []
    for a in turns:
        start, end = lanes[f"{a['from']}_{a['fromLane']}"], lanes[f"{a['to']}_{a['toLane']}"]
        gap, at, via = 0.0, start[0][-1], a.get("via")
        while via:
            shape, speed = lanes[via]
            gap = max(gap, math.dist(xy(at), xy(shape[0])))
            if speed > max(start[1], end[1]) + 0.005:
                fast.append(via)
            at, via = shape[-1], inner.get(via)
        gaps.append(max(gap, math.dist(xy(at), xy(end[0][0]))))
    return round(max(gaps), 2), sum(g > 0.5 for g in gaps), len(turns), sorted(set(fast))


def moves(path, junctions, pieces):
    """{(road in, road out)} at the junctions, going straight through removed pieces."""
    city = Map(path)
    after = collections.defaultdict(set)
    for k in city.keys:
        if k[0] == "connection" and not k[1].startswith(":"):
            after[k[1]].add(k[2])
    out = set()
    for a, (_, end) in city.roads.items():
        if end not in junctions or a in pieces:
            continue
        todo, seen = list(after[a]), set()
        while todo:
            b = todo.pop()
            if b in seen:
                continue
            seen.add(b)
            if b in pieces:
                todo += after[b]
            else:
                out.add((a, b))
    return out


# ---- loading in SUMO and the cars ------------------------------------------------------------------

def few_cars(routes, city, pairs, out):
    """One short trip per road into a crossing, cut out of the real routes, all starting at time 0."""
    here = {r[k] for r in pairs for k in ("junction_a", "junction_b")}
    pieces = drawings.pieces_of(pairs)
    into = {r for r, (_, end) in city.roads.items() if end in here and r not in pieces}
    root, found = ET.Element("routes"), set()
    for _, car in ET.iterparse(routes):
        if car.tag != "vehicle":
            continue
        edges = car.find("route").get("edges").split()
        for i, e in enumerate(edges):
            if e in into - found:
                j = i + 2
                while j <= len(edges) and edges[j - 1] in pieces:
                    j += 1
                part = edges[i:j + 1]
                if len(part) > 1 and part[-1] not in pieces:
                    new = ET.SubElement(root, "vehicle", id=f"few{len(found)}", depart="0.00",
                                        departLane="best", departSpeed="0.00")
                    ET.SubElement(new, "route", edges=" ".join(part))
                    found.add(e)
        car.clear()
    write(root, out)
    return len(found), len(into)


def run_sumo(net, cars, folder):
    """60 s in SUMO; returns (its warnings and errors, cars that set off)."""
    done = subprocess.run([drawings.SUMO("sumo"), "-n", str(net), "-r", str(cars), "--end", "60", "--no-step-log",
                           "--tripinfo-output", str(folder / "trips.xml"), "--tripinfo-output.write-unfinished"],
                          capture_output=True, text=True, timeout=1800)
    require(done.returncode == 0, "SUMO failed: " + done.stderr[-600:])
    warnings = collections.Counter(l for l in done.stderr.splitlines() if l.startswith(("Warning", "Error")))
    return warnings, len(ET.parse(folder / "trips.xml").getroot().findall("tripinfo"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--drawings", "--routes", "--out"):
        ap.add_argument(name, required=True)
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    city = Map(args.net)
    pairs, left = patchable(city, learned_test.usable())
    print("pairs patched", len(pairs), "| left out (named in a roundabout record):",
          [(r["junction_a"], r["junction_b"], r["planned_cars"]) for r in left], flush=True)
    here = {r[k] for r in pairs for k in ("junction_a", "junction_b")}
    pieces = drawings.pieces_of(pairs)
    before_moves = moves(args.net, here, pieces)
    failed = False
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        tmp = Path(tmp)
        print("few cars: roads into a crossing with one (of all)", few_cars(args.routes, city, pairs, tmp / "few.xml"))
        base, set_off = run_sumo(args.net, tmp / "few.xml", tmp)
        print("untouched map: cars set off", set_off, "| warnings", sum(base.values()), dict(base))
        print("untouched map, at the crossings: (worst gap m, turns with a gap over 0.5 m, of all, faster than both roads)",
              crossing_facts(args.net, here))
        for kind in KINDS:
            source = Path(args.drawings) / f"{kind}.net.xml"
            drawing = Map(source if source.exists() else str(source) + ".gz")
            target = out / f"{kind}.net.xml.gz"
            part = out / f"{kind}.part.xml.gz"
            side = patch(city, drawing, pairs, part)
            changed, wrong = check(args.net, part, pairs)
            print(f"\n== {kind}\nchanged elements: ")
            for (sort, what), n in sorted(changed.items()):
                print(f"   {sort}, {what}: {n}")
            print("differences that must not be there:", wrong[:10] or "none")
            require(not wrong, "the patch changed something else")
            part.rename(target)
            new_here = here | {j for j in Map(target).nodes if j.startswith(median.NEW)}
            after = moves(target, new_here, pieces)
            print("turns road-to-road at the crossings: lost", sorted(before_moves - after)[:6],
                  len(before_moves - after), "| gained", len(after - before_moves), sorted(after - before_moves)[:6])
            print("(worst gap m, turns with a gap over 0.5 m, of all, faster than both roads):", crossing_facts(target, new_here))
            print("worst distance of a new lane end beside the old lane line, m:", round(max(side.values()), 2))
            drawing.here = new_here
            far = other_lengths(target, drawing)
            print("touching roads over 0.5 m from the drawing's length:", len(far), far[:5])
            # loading: the same few trips, moved onto the patched map
            try:
                drawings.new_cars(tmp / "few.xml", target, pairs, kind, tmp / f"few_{kind}.xml")
                warnings, set_off = run_sumo(target, tmp / f"few_{kind}.xml", tmp)
                print("SUMO 60 s: cars set off", set_off, "| warnings", sum(warnings.values()), "| new:",
                      dict(warnings - base) or "none", "| gone:", dict(base - warnings) or "none")
                failed |= bool(warnings - base)
                drawings.new_cars(args.routes, target, pairs, kind, tmp / f"cars_{kind}.xml")
                old_cars = {v.get("id"): v.find("route").get("edges") for v in read(args.routes).findall("vehicle")}
                cars = read(tmp / f"cars_{kind}.xml").findall("vehicle")
                print("all cars drivable:", len(cars), "of", len(old_cars), "| routes changed",
                      sum(v.find("route").get("edges") != old_cars[v.get("id")] for v in cars))
                (tmp / f"cars_{kind}.xml").unlink()
            except ValueError as error:
                print("CARS FAILED:", error)
                failed = True
            print(flush=True)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
