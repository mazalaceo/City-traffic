"""ASSUMED signal programmes, using a strict text-only whitelist."""

import argparse
from collections import Counter
import gzip
import itertools
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from common import APPROACHES, DATA, HERE, NET, PROGRAMS, TARGET, attrs, blocks, checksum, write_json


def set_attr(text, key, value):
    if f' {key}="' in text.split("\n", 1)[0]:
        return re.sub(rf' {key}="[^"]*"', f' {key}="{value}"', text, count=1)
    pos = text.find("/>")
    if pos < 0:
        pos = text.find(">")
    return text[:pos].rstrip() + f' {key}="{value}" ' + text[pos:]


def geometry(net):
    junction = None
    inner, turns, after = {}, [], {}
    for tag, text in blocks(net):
        a = attrs(text)
        if tag == "junction" and a.get("id") == TARGET:
            junction = ET.fromstring(text)
        elif tag == "edge" and a.get("id", "").startswith(":" + TARGET + "_"):
            for lane in ET.fromstring(text).findall("lane"):
                inner[lane.get("id")] = dict(lane.attrib)
        elif tag == "connection":
            if a.get("from") in APPROACHES:
                turns.append(a)
            elif a.get("from", "").startswith(":" + TARGET + "_"):
                after[f"{a['from']}_{a['fromLane']}"] = a.get("via")
    if junction is None or junction.get("type") != "priority":
        raise ValueError("Expected original unsignalised target")
    indices = {lane: i for i, lane in enumerate(junction.get("intLanes").split())}
    paths = {}
    for t in turns:
        via, path = t["via"], []
        while via:
            if via in path:
                raise ValueError("Internal path loop")
            path.append(via)
            via = after.get(via)
        t["index"] = indices[path[-1]]
        paths[t["index"]] = path
    turns.sort(key=lambda t: t["index"])
    if [t["index"] for t in turns] != list(range(len(junction.findall("request")))):
        raise ValueError("Movement numbering does not cover request table")
    requests = [dict(r.attrib) for r in junction.findall("request")]
    crossing_seconds = max((sum(float(inner[l]["length"]) for l in p) + 5) /
                           min(float(inner[l]["speed"]) for l in p) for p in paths.values())
    return dict(turns=turns, requests=requests, internal=inner, paths=paths,
                clearance=math.ceil(crossing_seconds) + 1, moving_clearance_s=crossing_seconds)


def bit(requests, i, field, j):
    return requests[i][field][::-1][j] == "1"


def stage_times(kind, g):
    count = 2 if kind == "permissive" else 4
    green = 90 / count - 4 - g["clearance"]
    # Whole-second greens keep all approaches equal at a one-second step.
    if kind == "equal":
        green = math.floor(green)
    clearing = 90 / count - 4 - green
    return count, green, clearing


def validate(phases, g, west_right=False, *, kind):
    n, requests = len(g["turns"]), g["requests"]
    if not phases or len(phases) % 3:
        raise ValueError("Incomplete green/yellow/clearance sequence")
    count, green, clearing = stage_times(kind, g)
    if len(phases) != count * 3 or clearing < g["clearance"]:
        raise ValueError("Wrong stage count or clearing time below minimum")
    if abs(sum(p["duration"] for p in phases) - 90) > 1e-8:
        raise ValueError("Cycle is not 90 s")
    for i in range(n):
        if not any(p["state"][i] in "Gg" for p in phases):
            raise ValueError("Movement has no green")
    for p in phases:
        s = p["state"]
        if len(s) != n or p["duration"] <= 0:
            raise ValueError("Bad phase")
        for i, j in itertools.combinations(range(n), 2):
            if s[i] not in "Gg" or s[j] not in "Gg":
                continue
            if not (bit(requests, i, "foes", j) or bit(requests, j, "foes", i)):
                continue
            if s[i] == s[j] == "G":
                raise ValueError(f"Conflicting priority greens {i}, {j}")
            yielding = ((s[i] == "g" and bit(requests, i, "response", j)) or
                        (s[j] == "g" and bit(requests, j, "response", i)))
            if not yielding:
                raise ValueError(f"Conflict has no yielding rule {i}, {j}")
    for p, y, red in zip(phases[::3], phases[1::3], phases[2::3]):
        if any(s not in "Ggr" for s in p["state"]):
            raise ValueError("Invalid green stage")
        if p["duration"] != green or y["duration"] != 4 or red["duration"] != clearing:
            raise ValueError("Missing yellow/clearance")
        for i, signal in enumerate(p["state"]):
            if west_right and i == 13:
                continue
            if y["state"][i] != ("y" if signal in "Gg" else "r") or red["state"][i] != "r":
                raise ValueError("Unsafe change of phase")


def programme(kind, g, west_right=False):
    stages = []
    if kind == "permissive":
        stages = [(set((APPROACHES[0], APPROACHES[2])), None),
                  (set((APPROACHES[1], APPROACHES[3])), None)]
    elif kind == "protected":
        for pair in ((APPROACHES[0], APPROACHES[2]), (APPROACHES[1], APPROACHES[3])):
            stages += [(set(pair), False), (set(pair), True)]
    elif kind == "equal":
        stages = [({a}, None) for a in APPROACHES]
    else:
        raise ValueError("Unknown programme")
    _, green, clearing = stage_times(kind, g)
    phases = []
    for approaches, left in stages:
        state = []
        for t in g["turns"]:
            active = t["from"] in approaches and (left is None or (t["dir"] in "lL") == left)
            state.append("g" if active and kind == "permissive" and t["dir"] in "lL" else "G" if active else "r")
        yellow = ["y" if s in "Gg" else "r" for s in state]
        red = ["r"] * len(state)
        if west_right:
            if g["turns"][13]["from"] != APPROACHES[3] or g["turns"][13]["dir"] != "r":
                raise ValueError("West right identification changed")
            for s in (state, yellow, red):
                s[13] = "g"
        phases += [dict(duration=d, state="".join(s)) for d, s in ((green, state), (4, yellow), (clearing, red))]
    validate(phases, g, west_right, kind=kind)
    return phases


def logic(kind, phases):
    text = f'    <tlLogic id="{TARGET}" type="static" programID="{kind}" offset="0">\n'
    text += "".join(f'        <phase duration="{p["duration"]:g}" state="{p["state"]}"/>\n' for p in phases)
    return text + "    </tlLogic>\n"


def altered(tag, text, lookup):
    a = attrs(text)
    if tag == "junction" and a.get("id") == TARGET:
        return set_attr(text, "type", "traffic_light")
    if tag == "connection" and a.get("from") in APPROACHES:
        key = tuple(a[k] for k in ("from", "to", "fromLane", "toLane"))
        if key not in lookup or "tl" in a:
            raise ValueError("Unexpected target connection")
        return set_attr(set_attr(text, "tl", TARGET), "linkIndex", str(lookup[key]))
    return text


def patch(net, out, kind, g, west_right=False):
    phases = programme(kind, g, west_right)
    lookup = {tuple(t[k] for k in ("from", "to", "fromLane", "toLane")): t["index"] for t in g["turns"]}
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part.gz")
    changed, before, after = Counter(), hashlib_new(), hashlib_new()
    if out.exists():
        proof = check(net, out, kind, g, west_right)
        for tag, text in blocks(net):
            if altered(tag, text, lookup) == text:
                before.update(text.encode())
        return dict(status="VERIFIED byte comparison; ASSUMED programme", programme=kind,
                    west_right=west_right, phases=phases, changed={"junction": 1, "connection": len(g["turns"])},
                    untouched_sha256=before.hexdigest(), **proof)
    inserted = False
    with gzip.open(part, "wt", encoding="utf-8") as stream:
        for tag, text in blocks(net):
            if not inserted and tag == "junction":
                stream.write(logic(kind + ("_west_right" if west_right else ""), phases))
                inserted = True
            new = altered(tag, text, lookup)
            stream.write(new)
            if new != text:
                changed[tag] += 1
            else:
                before.update(text.encode())
                after.update(new.encode())
    if changed != {"junction": 1, "connection": len(g["turns"])} or not inserted:
        raise ValueError("Wrong patch extent")
    part.replace(out)
    proof = check(net, out, kind, g, west_right)
    return dict(status="VERIFIED byte comparison; ASSUMED programme", programme=kind,
                west_right=west_right, phases=phases, changed=dict(changed),
                untouched_sha256=before.hexdigest(), **proof)


def hashlib_new():
    import hashlib
    return hashlib.sha256()


def check(net, patched, kind, g, west_right=False):
    """Independent pass: every original block, in order, must equal its whitelist transform."""
    lookup = {tuple(t[k] for k in ("from", "to", "fromLane", "toLane")): t["index"] for t in g["turns"]}
    new = iter(blocks(patched))
    count = inserted = 0
    for tag, text in blocks(net):
        actual_tag, actual_text = next(new)
        if actual_tag == "tlLogic" and attrs(actual_text).get("id") == TARGET:
            expected = logic(kind + ("_west_right" if west_right else ""), programme(kind, g, west_right))
            if actual_text != expected:
                raise ValueError("Wrong controller")
            inserted += 1
            actual_tag, actual_text = next(new)
        if actual_tag != tag or actual_text != altered(tag, text, lookup):
            raise ValueError("Byte proof failed outside exact whitelist")
        count += 1
    if next(new, None) is not None or inserted != 1:
        raise ValueError("Extra/missing patched elements")
    return dict(original_blocks_checked=count, byte_proof_passed=True,
                source_sha256=checksum(net), patched_sha256=checksum(patched))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--west-right", action="store_true")
    ap.add_argument("--only", choices=PROGRAMS)
    args = ap.parse_args()
    net = args.data / NET
    g = geometry(net)
    write_json(HERE / "evidence/geometry.json", dict(status="VERIFIED supplied network; MAPPED topology; ASSUMED paths",
               target=TARGET, **g))
    for kind in PROGRAMS:
        if args.only and kind != args.only:
            continue
        name = kind + ("_west_right" if args.west_right else "")
        proof = patch(net, HERE / "work" / (name + ".net.xml.gz"), kind, g, args.west_right)
        write_json(HERE / "evidence" / (name + "_proof.json"), proof)
        print(name, "PASS", proof["changed"], "clearance", g["clearance"], "cycle", 90, flush=True)


if __name__ == "__main__":
    main()
