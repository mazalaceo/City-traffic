"""Small file helpers. Facts about source maps are MAPPED (OpenStreetMap)."""

import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("DATA_ROOT", str(Path.home() / "data")))
NET = "v25p/working.net.xml.gz"
TARGET = "cluster_13131463703_13830563348_2083723203_2083723205_#1more"
SUMO_ROOT = Path(__import__("sumo").SUMO_HOME)
PROGRAMS = ("permissive", "protected", "equal")
APPROACHES = ("443496061#4~16", "198680844#1~6", "1010694249~13", "-198680844#5~4")


def checksum(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(path.suffix + ".part")
    with part.open("w") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    part.replace(path)


def attrs(text):
    return dict(re.findall(r'([\w:.]+)="([^"]*)"', text.split("\n", 1)[0]))


def blocks(path):
    """Yield original text blocks, retaining whitespace and the entire header."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as stream:
        header = []
        for line in stream:
            header.append(line)
            if line.startswith("<net "):
                break
        yield "header", "".join(header)
        for line in stream:
            tag = ""
            if line.startswith("    <") and not line.startswith(("    </", "    <!")):
                tag = re.match(r"\s*<(\w+)", line)[1]
                end = f"</{tag}>"
                if not line.rstrip().endswith(("/>", end)):
                    chunk = [line]
                    for more in stream:
                        chunk.append(more)
                        if more.startswith("    " + end):
                            break
                    line = "".join(chunk)
            yield tag, line


def settings(path):
    with Path(path).open() as stream:
        head = stream.read(15000)
    match = re.search(r"<sumoConfiguration\b.*?</sumoConfiguration>", head, re.S)
    if match is None:
        raise ValueError("Missing source SUMO configuration")
    return {e.tag: e.get("value") for group in ET.fromstring(match[0]) for e in group}


def events(path):
    """Preserve all lift formats, including collisions; reject unknown formats."""
    result = []
    for line in Path(path).read_text().splitlines():
        if "Teleporting vehicle '" not in line:
            continue
        v = re.search(r"Teleporting vehicle '([^']+)'", line)
        lane = re.search(r"lane='([^']+)'", line)
        t = re.search(r"time=([0-9.]+)", line)
        reason = re.search(r"waited too long \(([^)]+)\)", line)
        if not reason:
            reason = re.search(r"; ((?:junction )?collision) with vehicle", line)
        if not all((v, lane, t, reason)):
            raise ValueError("Unknown lift format")
        result.append(dict(vehicle=v[1], lane=lane[1], time=float(t[1].rstrip(".")), reason=reason[1]))
    return result


def routes(path):
    """Read individual routes; clear the root so large city files stay small."""
    context = ET.iterparse(path, events=("start", "end"))
    _, root = next(context)
    for event, e in context:
        if event != "end":
            continue
        if e.tag in ("flow", "trip"):
            raise ValueError("Individual routed vehicles required")
        if e.tag == "vehicle":
            r = e.find("route")
            if r is None:
                group = e.find("routeDistribution")
                if group is None or len(group) != 1:
                    raise ValueError("Ambiguous route")
                r = group[0]
            yield e, r.get("edges").split()
            root.clear()


def safe_options(options):
    """Keep behaviour; replace input/output paths separately in the runner."""
    paths = {"net-file", "route-files", "additional-files", "tripinfo-output", "vehroute-output", "log"}
    return {k: v for k, v in options.items() if k not in paths}
