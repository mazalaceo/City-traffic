"""Rebuild the city net from OpenStreetMap with the same options as the benchmark, plus small patches.

Why rebuild instead of editing the finished net: loading a finished SUMO net and saving it again
changes right-of-way at some junctions by itself.  Rebuilding from the same OpenStreetMap file
with the same options gives the benchmark back exactly, so every difference we then see comes
from our patch.  (netconvert is SUMO's program that turns a map into a road net.)
"""
import gzip
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import sumo

NETCONVERT = os.path.join(sumo.SUMO_HOME, "bin", "netconvert")


def options_of(net_path):
    """The netconvert options the net was built with (SUMO writes them in the file's first comment)."""
    opener = gzip.open if str(net_path).endswith(".gz") else open
    with opener(net_path, "rt", encoding="utf-8") as f:
        head = f.read(20000)
    found = re.search(r"<netconvertConfiguration.*?</netconvertConfiguration>", head, re.S)
    if not found:
        raise ValueError(f"{net_path}: no netconvert options in the file header")
    return ET.fromstring(found.group(0))


def build(options, osm, out, edges=None, connections=None, box=None, keep_pieces=False, joins=None):
    """Run netconvert.
    options      what options_of() returned
    osm          the OpenStreetMap file
    edges        {edge id: "lon,lat lon,lat ..."}  new drawn line of a road piece
    connections  [dict(from, to, fromLane, toLane, contPos)]  (see repair.py: list ALL of a road's turns)
    box          (lon_min, lat_min, lon_max, lat_max)  keep only this area (a small test copy)
    keep_pieces  do not merge road pieces (needed to learn the ids that patches must use)
    joins        [[node ids]]  map points that are really one junction
    """
    with tempfile.TemporaryDirectory() as tmp:
        cfg = ET.fromstring(ET.tostring(options))  # a copy we may change
        groups = {g.tag: g for g in cfg}
        groups["input"].find("osm-files").set("value", os.path.abspath(osm))
        groups["output"].find("output-file").set("value", os.path.abspath(out))
        if edges:
            path = os.path.join(tmp, "patch.edg.xml")
            with open(path, "w") as f:
                f.write("<edges>" + "".join(f'<edge id="{e}" shape="{s}"/>' for e, s in edges.items()) + "</edges>")
            ET.SubElement(groups["input"], "edge-files", value=path)
        if joins:
            path = os.path.join(tmp, "patch.nod.xml")
            with open(path, "w") as f:
                f.write("<nodes>" + "".join(f'<join nodes="{" ".join(j)}"/>' for j in joins) + "</nodes>")
            ET.SubElement(groups["input"], "node-files", value=path)
        if connections:
            path = os.path.join(tmp, "patch.con.xml")
            root = ET.Element("connections")
            for c in connections:
                ET.SubElement(root, "connection", {k: str(v) for k, v in c.items() if v is not None})
            ET.ElementTree(root).write(path)
            ET.SubElement(groups["input"], "connection-files", value=path)
        if box:
            ET.SubElement(groups["edge_removal"], "keep-edges.in-geo-boundary", value=",".join(map(str, box)))
        if keep_pieces:
            groups["processing"].find("geometry.remove").set("value", "false")
        path = os.path.join(tmp, "build.netccfg")
        ET.ElementTree(cfg).write(path)
        run = subprocess.run([NETCONVERT, "-c", path], capture_output=True, text=True)
        if run.returncode:
            errors = [l for l in run.stderr.splitlines() if not l.startswith("Warning")]
            raise RuntimeError("netconvert failed:\n" + "\n".join(errors[-30:]))
    return out
