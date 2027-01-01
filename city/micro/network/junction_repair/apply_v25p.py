"""Apply reviewed drawing edits to a new file and check every other byte."""
import gzip
import json
import sys
import tempfile
from itertools import zip_longest
from pathlib import Path

from cuts import HERE, PLACES, cuts, read, write, require
from drawing import fix

LIST = HERE / "accepted_v25p.json"


def changes(old, new, nodes):
    """Whitelist only drawing attributes at the named junction and its arms."""
    arms = {e.get("id") for e in old.findall("edge") if e.get("to") in nodes or e.get("from") in nodes}
    edits = {}
    for a, b in zip(old.iter(), new.iter(), strict=True):
        require(a.tag == b.tag, "element changed")
        if a.attrib == b.attrib:
            continue
        name = a.get("id", "")
        inside = name.startswith(":") and name[1:].rsplit("_", 2)[0] in nodes
        allowed = set()
        if a.tag == "lane":
            if inside:
                allowed = {"shape", "length"}
            elif name.rsplit("_", 1)[0] in arms:
                allowed = {"shape"}
        if a.tag == "junction" and inside and a.get("type") == "internal":
            allowed = {"x", "y"}
        keys = {k for k in a.attrib.keys() | b.attrib.keys() if a.get(k) != b.get(k)}
        require(keys <= allowed, f"unrelated edit {a.tag} {name} {keys}")
        edits[a.tag, name] = {k: (a.attrib[k], b.attrib[k]) for k in keys}
    return edits


def patches(source, places):
    require(len(set(places)) == len(places), "duplicate place")
    if not places:
        return {}
    specs = {int(s["name"].split()[-1]): s for s in json.loads((HERE / "accepted.json").read_text())}
    require(set(places) <= specs.keys(), "unknown drawing")
    # Include the same nearby arms used by the separation search.
    from cuts import nodes
    positions = nodes(source)
    areas = {}
    import math
    for p in places:
        areas[p] = {n for n, pos in positions.items()
                    if any(math.dist(pos[:2], positions[j][:2]) <= 20 for j in PLACES[p])}
    edits = {}
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "a.xml", Path(tmp) / "b.xml"
        for p, root in cuts(source, areas).items():
            write(root, a)
            fix(a, b, specs[p])
            patch = changes(root, read(b), set(PLACES[p]))
            require(patch and edits.keys().isdisjoint(patch), "empty or conflicting drawing")
            edits.update(patch)
    return edits


def edited(lines, edits):
    pending = dict(edits)
    for line in lines:
        if pending and line.lstrip().startswith((b'<lane id="', b'<junction id="')):
            tag, name, _ = line.split(b'"', 2)
            key = tag.split()[0][1:].decode(), name.decode()
            for attr, (old, new) in pending.pop(key, {}).items():
                match = f' {attr}="{old}"'.encode()
                require(line.count(match) == 1, f"unexpected source {key}")
                line = line.replace(match, f' {attr}="{new}"'.encode())
        yield line
    require(not pending, "some edits were not applied")


def verify(source, output, edits):
    with gzip.open(source) as original, gzip.open(output) as result:
        for i, (wanted, got) in enumerate(zip_longest(edited(original, edits), result)):
            require(wanted == got, f"unexpected network change on line {i+1}")


def apply(source, output, places):
    require(source.resolve() != output.resolve() and not output.exists(), "need a new output")
    require(output.name.endswith(".xml.gz"), "choose an .xml.gz file")
    edits = patches(source, places)
    if edits:
        with gzip.open(source) as original, gzip.open(output, "xb", compresslevel=2) as result:
            result.writelines(edited(original, edits))
    else:
        import shutil
        with source.open("rb") as original, output.open("xb") as result:
            shutil.copyfileobj(original, result)
    verify(source, output, edits)
    print(len(places), "places,", len(edits), "drawing elements changed, full comparison PASS")


if __name__ == "__main__":
    # python3 apply_v25p.py SOURCE.net.xml.gz NEW.net.xml.gz [LIST.json]; remove a number from the list to take that repair back
    chosen = Path(sys.argv[3]) if len(sys.argv) > 3 else LIST
    apply(Path(sys.argv[1]), Path(sys.argv[2]), json.loads(chosen.read_text()))
