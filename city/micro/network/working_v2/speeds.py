"""The speed rule for main roads that have no speed limit on the map.

SUMO's converter gives such a road 100 km/h (tertiary: 80).  The city model's written rule (speed_limit()
in city/scripts/build_inputs.py) is 60 instead.  ASSUMED: nearly every road here with a limit on the map
says 60.  As written, the rule also turns an untagged tertiary_link into 60, and leaves primary, secondary
and trunk links at the converter's 80.  Main roads that build.py adds get their own speeds (tertiary 50):
the two rules differ.

This file is also the quality gate "no main road without a speed limit keeps a converter default":

    python3 speeds.py NET --roads roads.json [--old-to-new old_to_new.json]
"""
import argparse
import gzip
import json
import re
import sys
import xml.etree.ElementTree as ET

from common import SUMO_HOME  # noqa: F401  (also puts the SUMO tools on the path)
import sumolib

ASSUMED_KMH = 60
# the kinds where the converter's own default is 100 or more, or 80 on a tertiary road
RULE_KINDS = ("motorway", "trunk", "primary", "secondary", "tertiary", "tertiary_link")
MAIN = ("motorway", "trunk", "primary", "secondary", "tertiary")


def tagged(tags):
    return any(k in tags for k in ("maxspeed", "maxspeed:forward", "maxspeed:backward"))


def needs_rule(tags):
    return tags.get("highway") in RULE_KINDS and not tagged(tags)


def add_assumed(ways):
    """Write the ASSUMED speed into the ways that need it, before conversion.  Returns those ways."""
    changed = [w for w in ways if needs_rule(w["tags"])]
    for w in changed:
        w["tags"] = dict(w["tags"], maxspeed=str(ASSUMED_KMH))
    return changed


def is_default(kind, kmh):
    """Is this the speed the converter fills in by itself on a main road?"""
    kind = kind.split("_")[0]
    return kind in MAIN and (kmh >= 100 or (kind == "tertiary" and kmh == 80))


def raw_names(found):
    """{name in a renamed map: the converter's own name}, from old_to_new.json."""
    return {(old if k == 0 else f"{old}~{k}"): raw for old, parts in (found or {}).items()
            for k, raw in enumerate(parts)}


def way_of(edge_id):
    """The map way a converter road piece comes from."""
    return re.sub(r"(-Added(On|Off)RampEdge|#.*|\+new)+$", "", edge_id).lstrip("-")


def way_tags(net_path, roads):
    """{way: tags}.  The download's own tags count; for added roads, the converter's input file (the net
    file names it in its header)."""
    with gzip.open(net_path, "rt", encoding="utf-8") if net_path.endswith(".gz") else \
            open(net_path, encoding="utf-8") as f:
        source = re.search(r'<osm-files value="([^"]+)"', f.read(20000))
    tags = {}
    if source:
        for way in ET.parse(source[1]).getroot().iter("way"):
            tags[way.get("id")] = {t.get("k"): t.get("v") for t in way.findall("tag")}
    with open(roads, encoding="utf-8") as f:
        for e in json.load(f)["elements"]:
            if e["type"] == "way":
                tags[str(e["id"])] = e.get("tags", {})
    return tags


def check(net, tags, found=None):
    """(main-road pieces that keep a converter default without a tag, tagged pieces whose speed differs)."""
    raw, bad, differs = raw_names(found), [], []
    for e in net.getEdges():
        if e.getFunction():
            continue
        t = tags.get(way_of(raw.get(e.getID(), e.getID())), {})
        kind, kmh = e.getType().replace("highway.", ""), round(e.getSpeed() * 3.6)
        row = {"road": e.getID(), "kind": kind, "km/h": kmh, "metres": round(e.getLength(), 1)}
        if not tagged(t):
            if is_default(kind, kmh):
                bad.append(row)
        elif t.get("maxspeed", str(kmh)) != str(kmh):
            differs.append(dict(row, tag=t["maxspeed"]))
    return bad, differs


def summary(bad, differs):
    return {"pieces": len(bad), "km": round(sum(r["metres"] for r in bad) / 1000, 1), "first": bad[:3],
            "tag and speed disagree": differs[:20], "how many disagree": len(differs)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("net")
    ap.add_argument("--roads", required=True, help="the downloaded roads.json: which roads have a tag")
    ap.add_argument("--old-to-new", help="old_to_new.json, for a map with the old road names given back")
    args = ap.parse_args(argv)
    found = None
    if args.old_to_new:
        with open(args.old_to_new, encoding="utf-8") as f:
            found = json.load(f)
    bad, differs = check(sumolib.net.readNet(args.net), way_tags(args.net, args.roads), found)
    print(("FAIL " if bad else "PASS ") + json.dumps(summary(bad, differs), ensure_ascii=False))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
