"""Correct only the speeds of a finished map, and keep its structure exactly (bench60 and v25p).

    python3 speed_patch.py --net IN.net.xml.gz --roads roads.json [--old-to-new old_to_new.json] \
        --out OUT.net.xml.gz

The roads are the ones the speed gate complains about (speeds.py): no limit on the map, converter default.
netconvert is run on the finished map with and without the new speeds (ramp guessing off).  Loading and
saving a map moves a few lane ends by itself, so only what DIFFERS between those two runs is copied into
the original file: lane speeds, the inside of junctions where right of way changes, and yellow times.
Edges, junctions, lanes, turns and the order of light phases stay as they were.
"""
import argparse
import collections
import gzip
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from common import SUMO_HOME
import speeds
import sumolib

ET.register_namespace("xsi", "http://www.w3.org/2001/XMLSchema-instance")


def converter(net, out, *more):
    with open(out + ".log", "w", encoding="utf-8") as log:
        subprocess.run([SUMO_HOME + "/bin/netconvert", "-s", net, "-o", out, *more], check=True, stdout=log,
                       stderr=log, env=dict(os.environ, SUMO_HOME=SUMO_HOME))


def read(path):
    """(the header comment with the converter settings, the map)."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        text = f.read()
    start = text.index("<net ")
    return text[:start], ET.fromstring(text[start:])


def junction_of(element):
    """Which junction an element of the map belongs to, and what sort of element it is."""
    if element.tag == "edge" and element.get("function") == "internal":
        return "inner road", re.sub(r"_\d+$", "", element.get("id"))[1:]
    if element.tag == "junction":
        if element.get("type") == "internal":
            return "waiting spot", re.sub(r"_\d+_\d+$", "", element.get("id"))[1:]
        return "junction", element.get("id")
    if element.tag == "connection":
        if element.get("from").startswith(":"):
            return "inner turn", re.sub(r"_\d+$", "", element.get("from"))[1:]
        if element.get("via"):
            return "turn", re.sub(r"_\d+_\d+$", "", element.get("via"))[1:]
    return None


def blocks(root):
    """{junction: everything inside it, in a form that can be compared}."""
    out = collections.defaultdict(list)
    plain = lambda e: (e.tag, tuple(sorted(e.attrib.items())), tuple(plain(c) for c in e))
    for e in root:
        key = junction_of(e)
        if key:
            out[key[1]].append(plain(e))
    return {k: sorted(v) for k, v in out.items()}


def turn_key(c):
    return c.get("from"), c.get("to"), c.get("fromLane"), c.get("toLane")


def lanes(root, inner):
    return {l.get("id"): l for e in root.findall("edge") if (e.get("function") == "internal") == inner
            and e.get("function") in (None, "internal") for l in e.findall("lane")}


def swap_junctions(root, patched, names):
    """Replace the inside of the named junctions by the patched one."""
    new = collections.defaultdict(list)
    for e in patched:
        key = junction_of(e)
        if key and key[1] in names:
            new[key].append(e)
    turns = {turn_key(e): e for (kind, _), v in new.items() if kind == "turn" for e in v}
    out, placed = [], set()
    for e in root:
        key = junction_of(e)
        if not key or key[1] not in names:
            out.append(e)
        elif key[0] == "turn":                       # a turn between two roads: same place, new attributes
            patched_turn = turns[turn_key(e)]
            e.attrib.clear()
            e.attrib.update(patched_turn.attrib)
            out.append(e)
        elif key not in placed:                      # the whole new set goes where the old one began
            out += new[key]
            placed.add(key)
    for key, elements in new.items():                # a sort the junction did not have before
        if key not in placed and key[0] != "turn":
            last = max(i for i, e in enumerate(out) if (junction_of(e) or ("",))[0] == key[0])
            out[last + 1:last + 1] = elements
    root[:] = out


def states(tl):
    return [p.get("state") for p in tl.findall("phase")]


def lights_only(path):
    """The light plans of a map, without reading the rest into memory."""
    out = ET.Element("lights")
    with gzip.open(path, "rb") as f:
        for _, e in ET.iterparse(f):
            if e.tag == "tlLogic":
                out.append(e)
            elif e.tag in ("edge", "junction", "connection"):
                e.clear()
    return out


def chains(root):
    """{turn between two roads: the lanes inside the junction that a car drives, in order}."""
    inner = lanes(root, True)
    then = {(c.get("from"), c.get("fromLane")): c.get("via") for c in root.findall("connection")
            if c.get("from").startswith(":")}
    out = {}
    for c in root.findall("connection"):
        if c.get("from").startswith(":"):
            continue
        via, chain = c.get("via"), []
        while via in inner and len(chain) < 5:
            chain.append(inner[via])
            via = then.get(tuple(via.rsplit("_", 1)))
        out[turn_key(c)] = chain
    return out


def cap_turns(root, corrected):
    """No turn next to a corrected road stays faster than both roads it joins.  netconvert's two runs do not
    show this where loading the map alone already lowers the turn's speed."""
    road = {i: float(l.get("speed")) for i, l in lanes(root, False).items()}
    for (a, b, from_lane, to_lane), chain in chains(root).items():
        if a in corrected or b in corrected:
            top = max(road[f"{a}_{from_lane}"], road[f"{b}_{to_lane}"])
            for lane in chain:
                if float(lane.get("speed")) > top + 0.005:
                    lane.set("speed", f"{top:.2f}")


def set_yellows(root, without, patched):
    """Copy what netconvert's new speeds do to the light times.  Phase order and colours never change.
    Returns {light: what was done}."""
    done = {}
    get = lambda r: {(t.get("id"), t.get("programID")): t for t in r.findall("tlLogic")}
    before, after = get(without), get(patched)
    for key, tl in get(root).items():
        if key not in before or key not in after:
            done[key[0]] = "left as it was (netconvert builds no plan for it)"
            continue
        a, b, mine = before[key], after[key], tl.findall("phase")
        times = lambda x: [p.get("duration") for p in x.findall("phase")]
        if times(a) == times(b):
            continue
        if times(a) == [p.get("duration") for p in mine] and states(a) == states(b):
            for p, q in zip(mine, b.findall("phase")):     # netconvert's own plan: take its new times
                for name in ("duration", "minDur", "maxDur"):
                    if q.get(name) is not None:
                        p.set(name, q.get(name))
            done[key[0]] = "netconvert's new times"
            continue
        yellow = lambda x: {float(p.get("duration")) for p in x.findall("phase") if "y" in p.get("state")}
        old, new = max(yellow(a)), max(yellow(b))
        changed = 0
        for i, p in enumerate(mine):                       # only the yellow; its seconds go to the green
            if ("y" in p.get("state") and float(p.get("duration")) == old and new < old
                    and "g" in mine[i - 1].get("state").lower()):
                p.set("duration", f"{new:g}")
                mine[i - 1].set("duration", f"{float(mine[i - 1].get('duration')) + old - new:g}")
                changed += 1
        done[key[0]] = f"yellow {old:g} -> {new:g} s only (netconvert would also change the stages)" \
            if changed else "left as it was"
    return done


def structure(root):
    """What must not change at all."""
    return {"roads": {(e.get("id"), e.get("from"), e.get("to"), e.get("type"), len(e.findall("lane")))
                      for e in root.findall("edge") if not e.get("function")},
            "lane lengths and lines": {(i, l.get("length"), l.get("shape")) for i, l in lanes(root, False).items()},
            "junctions": {(j.get("id"), j.get("type"), j.get("shape")) for j in root.findall("junction")
                          if j.get("type") != "internal"},
            "turns": {turn_key(c) for c in root.findall("connection") if not c.get("from").startswith(":")},
            "light phase order": {(t.get("id"), t.get("programID"), tuple(states(t)))
                                  for t in root.findall("tlLogic")}}


def speed_facts(root):
    """The things that may follow from speed, noted down small."""
    return {"road": {i: l.get("speed") for i, l in lanes(root, False).items()},
            "inner": {i: l.get("speed") for i, l in lanes(root, True).items()},
            "letters": {turn_key(c): c.get("state") for c in root.findall("connection")
                        if not c.get("from").startswith(":")},
            "times": {t.get("id"): [p.get("duration") for p in t.findall("phase")]
                      for t in root.findall("tlLogic")}}


def follows(a, b):
    """What did change between two speed_facts."""
    changed = lambda k: sum(a[k][i] != b[k][i] for i in set(a[k]) & set(b[k]))
    return {"road lanes with a new speed": changed("road"),
            "lanes inside junctions with a new speed": changed("inner"),
            "lanes inside junctions added (new waiting spots)": len(set(b["inner"]) - set(a["inner"])),
            "lanes inside junctions removed": len(set(a["inner"]) - set(b["inner"])),
            "turns with another right-of-way letter": dict(collections.Counter(
                f"{v} -> {b['letters'][k]}" for k, v in a["letters"].items() if v != b["letters"][k])),
            "lights with new times": changed("times")}


def patch(net, roads, out, found=None):
    work = out + ".work"
    os.makedirs(work, exist_ok=True)
    bad, _ = speeds.check(sumolib.net.readNet(net), speeds.way_tags(net, roads), found)
    edges = os.path.join(work, "speeds.edg.xml")
    with open(edges, "w", encoding="utf-8") as f:
        f.write("<edges>\n" + "".join(f'<edge id="{r["road"]}" speed="{speeds.ASSUMED_KMH / 3.6:.2f}"/>\n'
                                      for r in bad) + "</edges>\n")
    runs = {name: os.path.join(work, name + ".net.xml.gz") for name in ("same", "new", "same_tls", "new_tls")}
    converter(net, runs["same"])
    converter(net, runs["new"], "-e", edges)
    converter(net, runs["same_tls"], "--tls.rebuild", "true")
    converter(net, runs["new_tls"], "-e", edges, "--tls.rebuild", "true")

    header, root = read(net)
    s0, facts = structure(root), speed_facts(root)
    same, new = read(runs["same"])[1], read(runs["new"])[1]
    # junctions where more than speeds changed: right of way or waiting spots
    drop_speed = lambda b: {k: [(t, tuple(a for a in attrs if a[0] != "speed"),
                                 tuple((c[0], tuple(a for a in c[1] if a[0] != "speed"), c[2]) for c in kids))
                                for t, attrs, kids in v] for k, v in b.items()}
    raw = blocks(same)
    was, now = drop_speed(raw), drop_speed(blocks(new))
    changed = {j for j in set(was) | set(now) if was.get(j) != now.get(j)}
    original = blocks(root)
    moved = sorted(j for j in changed if original.get(j) != raw.get(j))
    # `moved`: junctions shaped by hand in earlier steps, which loading the map alone rebuilds.  They keep
    # their shapes and their right of way; only their speeds change.
    del raw, was, now, original
    swap_junctions(root, new, changed - set(moved))
    # speeds of the listed roads, then of every turn through a junction whose speed netconvert changes
    a, b, mine = lanes(same, False), lanes(new, False), lanes(root, False)
    for i in set(a) & set(b) & set(mine):
        if a[i].get("speed") != b[i].get("speed"):
            mine[i].set("speed", b[i].get("speed"))
    a, b, mine = chains(same), chains(new), chains(root)
    for turn in set(a) & set(b) & set(mine):
        was, now = ([lane.get("speed") for lane in c[turn]] for c in (a, b))
        if was != now and now:
            for k, lane in enumerate(mine[turn]):
                lane.set("speed", now[min(k, len(now) - 1)])
    del same, new
    cap_turns(root, {r["road"] for r in bad})
    lights = set_yellows(root, lights_only(runs["same_tls"]), lights_only(runs["new_tls"]))

    with gzip.open(out, "wt", encoding="utf-8") as f:
        f.write(header + ET.tostring(root, encoding="unicode") + "\n")
    s1 = structure(root)
    return {"map": os.path.abspath(out), "from": os.path.abspath(net),
            "road pieces given the ASSUMED speed": len(bad), "km": speeds.summary(bad, [])["km"],
            "differences that must be zero": {k: len(s0[k] ^ s1[k]) for k in s0},
            "follows from speed": follows(facts, speed_facts(root)),
            "junctions whose inside was replaced": sorted(changed - set(moved)),
            "junctions that keep their old right of way (shaped by hand; only speeds changed)": moved,
            "lights": dict(collections.Counter(lights.values())), "lights one by one": lights}


def main(argv=None):
    ap = argparse.ArgumentParser()
    for name in ("--net", "--roads", "--out"):
        ap.add_argument(name, required=True)
    ap.add_argument("--old-to-new", help="old_to_new.json, for a map with the old road names given back")
    args = ap.parse_args(argv)
    found = None
    if args.old_to_new:
        with open(args.old_to_new, encoding="utf-8") as f:
            found = json.load(f)
    report = patch(args.net, args.roads, args.out, found)
    with open(args.out + ".json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in report.items() if k not in ("lights one by one",
                      "junctions whose inside was replaced")}, indent=1))
    return 1 if any(report["differences that must be zero"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
