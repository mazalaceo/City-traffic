"""
Turn the map we downloaded (OpenStreetMap, JSON format) into the XML format that
SUMO's `netconvert` tool reads. Nothing is changed except the file format.

Usage: python3 osm_json_to_xml.py roads.json [relations.json] out.osm.xml
"""
import json
import sys
from xml.sax.saxutils import quoteattr as q

*inputs, out = sys.argv[1:]
elements = {}
for path in inputs:
    for e in json.load(open(path))["elements"]:
        elements[(e["type"], e["id"])] = e

nodes = [e for (t, _), e in elements.items() if t == "node" and "lat" in e]
ways = [e for (t, _), e in elements.items() if t == "way"]
way_ids = {w["id"] for w in ways}
# keep only turn restrictions whose roads are all in our map
rels = [e for (t, _), e in elements.items() if t == "relation"
        and e.get("tags", {}).get("type") == "restriction"
        and all(m["type"] != "way" or m["ref"] in way_ids for m in e["members"])]


def tags(e):
    return "".join(f"<tag k={q(k)} v={q(v)}/>" for k, v in e.get("tags", {}).items())


with open(out, "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<osm version="0.6">\n')
    for n in nodes:
        f.write(f'<node id="{n["id"]}" lat="{n["lat"]}" lon="{n["lon"]}" version="1">{tags(n)}</node>\n')
    for w in ways:
        f.write(f'<way id="{w["id"]}" version="1">' + "".join(f'<nd ref="{i}"/>' for i in w["nodes"])
                + tags(w) + "</way>\n")
    for r in rels:
        f.write(f'<relation id="{r["id"]}" version="1">'
                + "".join(f'<member type="{m["type"]}" ref="{m["ref"]}" role={q(m["role"])}/>' for m in r["members"])
                + tags(r) + "</relation>\n")
    f.write("</osm>\n")
print(f"{len(nodes)} points, {len(ways)} road pieces, {len(rels)} turn restrictions -> {out}")
