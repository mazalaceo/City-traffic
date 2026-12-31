"""Make a local edit and check the saved net against its source."""
import difflib
import json
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from shared import checks, compare, read, require, runfiles, write


def junction(root, node):
    return next(j for j in root.findall("junction") if j.get("id") == node)


def connections(root, node):
    arms = {e.get("id") for e in root.findall("edge") if e.get("to") == node}
    return [c for c in root.findall("connection") if c.get("from") in arms]


def move(c):
    return tuple(c.get(k) for k in ("from", "fromLane", "to", "toLane"))


def convert(base, patch, flag):
    with tempfile.TemporaryDirectory() as tmp:
        src, dest = Path(tmp) / "patch.xml", Path(tmp) / "result.xml"
        write(patch, src)
        cmd = [runfiles.sumo_binary("netconvert"), "-s", str(base), flag, str(src),
               "--offset.disable-normalization", "--no-turnarounds", "-o", str(dest)]
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=1200)
        require(done.returncode == 0, done.stderr)
        return read(dest)


def merge(base, root, node, case):
    """Use netconvert for the rules only. Keep the original drawing."""
    old = junction(root, node)
    require(old.get("type") in ("priority", "zipper"), "need an unsignalled merge")
    feeds = {}
    for c in connections(root, node):
        feeds.setdefault((c.get("to"), c.get("toLane")), set()).add(c.get("from"))
    merging = set().union(*(arms for arms in feeds.values() if len(arms) > 1))
    require(merging and ("yield" not in case or case["yield"] in merging),
            "need arms that merge into a common lane")
    require((case.get("zipper") is True) != ("yield" in case), "choose one merge rule")
    if case.get("zipper"):
        patch = ET.Element("nodes")
        ET.SubElement(patch, "node", id=node, type="zipper")
        rebuilt = convert(base, patch, "-n")
    else:
        arm = case["yield"]
        arms = {e.get("id"): int(e.get("priority", "-1")) for e in root.findall("edge") if e.get("to") == node}
        require(arm in arms and len(arms) >= 2 and old.get("type") == "priority", "bad yielding arm")
        patch = ET.Element("edges")
        priority = max(p for road, p in arms.items() if road != arm) - 1
        ET.SubElement(patch, "edge", id=arm, priority=str(priority))
        rebuilt = convert(base, patch, "-e")
    new = junction(rebuilt, node)
    current = {move(c): c for c in connections(root, node)}
    changed = {move(c): c for c in connections(rebuilt, node)}
    require(current.keys() == changed.keys() and old.get("intLanes") == new.get("intLanes")
            and all(c.get("via") == changed[k].get("via") for k, c in current.items()),
            "merge rebuild changed the lane layout")
    for k, c in current.items():
        c.set("state", changed[k].get("state"))
    if not case.get("zipper"):
        require(all(c.get("state") == "m" for k, c in current.items() if k[0] == arm),
                "could not give this arm lower priority")
    old.set("type", new.get("type"))
    old[:] = new.findall("request") + [c for c in old if c.tag != "request"]


def make(base, node, case, folder):
    root = read(base)
    require(connections(root, node), "junction has no movements")
    kind = case["kind"]
    if kind == "merge":
        merge(base, root, node, case)
    elif kind != "base":
        edit(base, root, node, case)

    path = folder / "net.xml"
    write(root, path)
    plan = ET.Element("additional")
    plan.extend(root.findall("tlLogic"))
    write(plan, folder / "lights.xml")
    check = checks.check_signals(checks.Net(path))
    require(check["status"] == "PASS", check["lines"])
    require(not any(f["severity"] == "warning" and f["kind"] in {
        "both-priority", "not-checked", "wrong-priority", "no-yellow", "state-length"
    } for f in check["data"]["found"]),
            check["lines"])
    changes = {k: v for k, v in compare.compare(base, path).items() if v}
    check_scope(base, path, node, kind, changes)
    diff = difflib.unified_diff(base.read_text().splitlines(True), path.read_text().splitlines(True),
                                "base.xml", "net.xml", n=0)
    (folder / "net.diff").write_text("".join(diff))
    (folder / "changes.json").write_text(json.dumps(changes, indent=2))


def check_scope(base, path, node, kind, changes):
    """Check the actual files, including durations missed by the movement comparison."""
    original, result = read(base), read(path)
    def fixed_parts(root):
        ET.indent(root)
        # Include properties the movement comparison does not cover, such as speed limits.
        light_ids = {c.get("tl") for c in connections(root, node)}
        local = set(connections(root, node))
        fixed = []
        for item in root:
            name = item.get("id", "")
            if item.tag == "tlLogic" and name in light_ids and kind not in ("merge", "base"):
                continue
            if kind in ("merge", "lanes", "prohibited"):
                if item in local or (item.tag == "junction" and name == node):
                    continue
                if kind != "merge" and (name.startswith(f":{node}_") or
                                        item.get("from", "").startswith(f":{node}_")):
                    continue
            fixed.append(ET.tostring(item).strip())
        return fixed

    require(fixed_parts(original) == fixed_parts(result), "unrelated net change")
    for key in changes:
        if key.startswith("junctions"):
            require(changes[key] == [node], "change outside junction")
        if key.startswith("road") or key == "waiting spots changed":
            raise ValueError(f"unrelated change: {changes[key]}")
    if kind == "merge":
        require(set(changes) <= {"junctions whose right of way changed"}, "unrelated merge change")
    if kind in ("timing", "protected", "permissive"):
        require(set(changes) <= {"movements whose light changed"}, "changed more than lights")
    if kind in ("lanes", "prohibited"):
        # Every surviving lane-to-lane path must keep its drawing, speed and waiting point.
        def paths(root):
            by_id = {l.get("id"): l for l in root.iter("lane")}
            nxt = {(c.get("from"), c.get("fromLane")): c.get("via")
                   for c in root.findall("connection") if c.get("via")}
            return {move(c): [{k: v for k, v in by_id[lane].items() if k not in ("id", "index")}
                              for lane in compare.waiting.chain(c.get("via"), nxt)]
                    for c in connections(root, node)}
        old, new = paths(original), paths(result)
        require(all(old[k] == new[k] for k in old.keys() & new.keys()), "changed a surviving path")
    for a, b in zip(original.findall("tlLogic"), result.findall("tlLogic"), strict=True):
        if ET.tostring(a) != ET.tostring(b):
            require(a.get("id") == controller(original, node).get("id"), "changed another light")
            changes["light plan before and after"] = [
                [[p.get("duration"), p.get("state")] for p in plan] for plan in (a, b)]


def controller(root, node):
    links = connections(root, node)
    tls = {c.get("tl") for c in links}
    require(len(tls) == 1 and None not in tls, "need one traffic light")
    require(len([c for c in root.findall("connection") if c.get("tl") in tls]) == len(links),
            "shared traffic light")
    plans = [t for t in root.findall("tlLogic") if t.get("id") in tls]
    require(len(plans) == 1 and all(p.tag == "phase" and "next" not in p.attrib for p in plans[0]),
            "need one sequential light plan")
    return plans[0]


def without(values, gone):
    return [v for i, v in enumerate(values) if i not in gone]


def prohibit(root, node, links):
    """Remove the turn, including its internal lanes and rows AND columns of the conflict table."""
    light = controller(root, node)
    lost = {a["li"] for a in links}
    lanes = {lane for a in links for lane in a["chain"]}
    indices = {a["request"] for a in links}
    require(None not in indices and lanes, "missing internal lanes")
    for phase in light:
        phase.set("state", "".join(without(phase.get("state"), lost)))
    for c in list(connections(root, node)):
        k = int(c.get("linkIndex"))
        if k in lost:
            root.remove(c)
        else:
            c.set("linkIndex", str(k - sum(i < k for i in lost)))
    edges = {lane.rsplit("_", 1)[0] for lane in lanes}
    for e in root.findall("edge"):
        if e.get("id") in edges:
            require(all(l.get("id") in lanes for l in e.findall("lane")), "shared internal edge")
            root.remove(e)
    for c in root.findall("connection"):
        if c.get("from") in edges:
            root.remove(c)
    for j in root.findall("junction"):
        if j.get("id") in lanes:
            root.remove(j)
            continue
        for key in ("incLanes", "intLanes"):
            names = j.get(key, "").split()
            if lanes.intersection(names):
                j.set(key, " ".join(n for n in names if n not in lanes))
    center = junction(root, node)
    for r in center.findall("request"):
        i = int(r.get("index"))
        if i in indices:
            center.remove(r)
            continue
        r.set("index", str(i - sum(k < i for k in indices)))
        for key in ("foes", "response"):
            # The rightmost bit is movement zero.
            r.set(key, "".join(without(r.get(key)[::-1], indices))[::-1])


def recolor(phase, indices, color):
    state = phase.get("state")
    phase.set("state", "".join(color if i in indices else c for i, c in enumerate(state)))


def left_plan(light, net, links, case):
    indices = {a["li"] for a in links}
    all_links = net.links_of(light.get("id"))
    # Find the green shared with the straight traffic that has priority.
    def shared(phase):
        state = phase.get("state")
        return all(any(b["dir"] == "s" and state[b["li"]] == "G" and net.foes(a, b)
                       and net.yields(a, b) for b in all_links) for a in links)

    choices = [i for i, p in enumerate(light) if shared(p)]
    if "phase" in case:
        choices = [i for i in choices if i == case["phase"]]
    require(len(choices) == 1, "need one opposing green, specify phase if ambiguous")
    index = choices[0]
    green = light[index]
    yellow = light[(index + 1) % len(light)]
    require("y" in yellow.get("state") and "y" not in green.get("state"), "expected green then yellow")
    for p in light:
        recolor(p, indices, "r")
    if case["kind"] == "permissive":
        recolor(green, indices, "g")
        recolor(yellow, indices, "y")
        return

    arrow = case["seconds"]
    require(type(arrow) is int and arrow > 0, "invalid arrow seconds")
    cost = arrow + float(yellow.get("duration"))
    for key in ("duration", "maxDur"):
        if key in green.attrib:
            left = float(green.get(key)) - cost
            require(left >= float(green.get("minDur", 1)), "arrow does not fit")
            green.set(key, f"{left:g}")
    for offset, color, seconds in [(0, "G", arrow), (1, "y", yellow.get("duration"))]:
        phase = ET.Element("phase", duration=str(seconds), state="r" * len(green.get("state")))
        recolor(phase, indices, color)
        light.insert(index + offset, phase)


def timing(light, case):
    red, split = case["all_red"], case["greens"]
    require(type(red) is int and red in (0, 2) and all(type(n) is int and n > 0 for n in split),
            "invalid timing")
    parts = [p for p in light if set(p.get("state")) != {"r"}]
    require(len(parts) == 2 * len(split), "one duration per green")
    light[:] = []
    light.set("type", "static")
    for i, seconds in enumerate(split):
        green, yellow = parts[2*i:2*i+2]
        require(set(green.get("state")) <= set("rGg") and "y" in yellow.get("state"),
                "expected alternating green and yellow")
        if red:
            require(set(yellow.get("state")) <= set("ry"), "all-red would interrupt a continuing green")
        for phase in (green, yellow):
            for key in ("minDur", "maxDur"):
                phase.attrib.pop(key, None)
            light.append(phase)
        green.set("duration", str(seconds))
        if red:
            ET.SubElement(light, "phase", duration=str(red), state="r" * len(green.get("state")))
    require(sum(float(p.get("duration")) for p in light) == case["cycle"], "wrong cycle length")


def edit(base, root, node, case):
    kind = case["kind"]
    if kind == "lanes":
        lanes(base, root, node, case)
        return
    light = controller(root, node)
    if kind == "timing":
        timing(light, case)
        return
    require(kind in {"prohibited", "permissive", "protected"}, "unknown variant")
    net = checks.Net(base)
    at = net.links_of(light.get("id"))
    links = [k for k in at if [k["frm"], k["to"]] == case["turn"]]
    require(links and all(k["dir"] in ("l", "L") for k in links), "expected a left turn")
    indices = {k["li"] for k in links}
    require(not any(k["li"] in indices and k not in links for k in at), "shared signal index")
    if kind == "prohibited":
        prohibit(root, node, links)
    else:
        left_plan(light, net, links, case)


def lanes(base, root, node, case):
    """Rebuild paths at this junction only. Match signal letters by road pair."""
    arm = case["from"]
    old = connections(root, node)
    before = {move(c) for c in old}
    wanted = {k for k in before if k[0] != arm}
    wanted.update((arm, str(i), to, str(j)) for i, to, j in case["links"])
    require({(a, b) for a, i, b, j in wanted} == {(a, b) for a, i, b, j in before},
            "lane use must keep the same turns")
    patch = ET.Element("connections")
    # Keep the original distance to each waiting spot, as in the repair connection patches.
    net = checks.Net(base)
    for c in old:
        if move(c) not in wanted:
            continue
        via = c.get("via")
        if any(k["chain"][:1] == [via] and len(k["chain"]) > 1 for k in net.links):
            attrs = {k: c.get(k) for k in ("from", "to", "fromLane", "toLane")}
            ET.SubElement(patch, "connection", attrs, contPos=str(net.lanes[via]["length"]))
    for tag, moves in [("delete", before - wanted), ("connection", wanted - before)]:
        for key in sorted(moves):
            ET.SubElement(patch, tag, dict(zip(("from", "fromLane", "to", "toLane"), key)))
    rebuilt = convert(base, patch, "-x")
    new = connections(rebuilt, node)
    require({move(c) for c in new} == wanted, "could not apply requested lane use")
    if any(c.get("tl") for c in old):
        light = controller(root, node)
        for p in light:
            colors = {}
            for c in old:
                pair = c.get("from"), c.get("to")
                letter = p.get("state")[int(c.get("linkIndex"))]
                require(colors.setdefault(pair, letter) == letter, "different lights for the same turn")
            ordered = sorted(new, key=lambda c: int(c.get("linkIndex")))
            require([int(c.get("linkIndex")) for c in ordered] == list(range(len(new))),
                    "expected a signal per connection")
            p.set("state", "".join(colors[c.get("from"), c.get("to")] for c in ordered))
            for c in new:
                c.set("tl", light.get("id"))

    def pieces(net):
        internal = {e.get("id") for e in net.findall("edge")
                    if e.get("id").startswith(":") and e.get("id")[1:].rsplit("_", 1)[0] == node}
        paths = [e for e in net.findall("edge") if e.get("id") in internal]
        inside = [j for j in net.findall("junction") if j.get("id").rsplit("_", 1)[0] in internal]
        links = [c for c in net.findall("connection") if c.get("from") in internal]
        return paths, inside, links + connections(net, node)

    for original, replacements in zip(pieces(root), pieces(rebuilt)):
        at = list(root).index(original[0]) if original else list(root).index(junction(root, node)) + 1
        for part in original:
            root.remove(part)
        root[at:at] = replacements
    center = junction(root, node)
    updated = junction(rebuilt, node)
    require(center.get("incLanes") == updated.get("incLanes"), "changed incoming lanes")
    center.set("intLanes", updated.get("intLanes"))
    center[:] = updated.findall("request") + [c for c in center if c.tag != "request"]
