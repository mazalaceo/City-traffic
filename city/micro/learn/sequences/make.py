"""Prepare both maps' 30 percent samples from unchanged full trip tables."""
import argparse
import gzip
import json
import lzma
from pathlib import Path
import random
import sys
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from city.micro.learn.sequences.common import (MICRO, SEEDS, SIDES, atomic, checked,
    digest, freeze, read, resolve, sync_dir, writer)


def control_module():
    sys.path.insert(0, str(MICRO / "network/working_v2"))
    sys.path.append("/opt/pylib")
    import control
    return control


def records(path):
    """Read trip instructions without retaining a city's XML tree."""
    cars, types, named = {}, [], {}
    opener = (lzma.open if str(path).endswith(".xz") else
              gzip.open if str(path).endswith(".gz") else open)
    with opener(path, "rb") as stream:
        for _, item in ET.iterparse(stream):
            if item.tag == "route" and item.get("id"):
                named[item.get("id")] = item.get("edges", "").split()
            elif item.tag == "vType":
                types.append(ET.tostring(item, encoding="unicode").strip())
            elif item.tag in ("flow", "person", "personFlow", "vTypeDistribution"):
                raise ValueError("only explicit cars and vType definitions are supported")
            elif item.tag in ("vehicle", "trip"):
                if any(child.tag != "route" for child in item):
                    raise ValueError("unsupported car instructions; refusing to drop them")
                attrs = dict(item.attrib)
                name = attrs.pop("id")
                depart = float(attrs.pop("depart"))
                if name in cars or not 0 <= depart < 5399:
                    raise ValueError("duplicate car or invalid departure")
                route = item.find("route")
                edges = (route.get("edges", "").split() if route is not None
                         else named.get(attrs.get("route")))
                first = edges[0] if edges else attrs.get("from")
                last = edges[-1] if edges else attrs.get("to")
                if not first or not last:
                    raise ValueError("missing trip ends")
                for key in ("from", "to", "route"):
                    attrs.pop(key, None)
                cars[name] = {"depart": depart, "from": first, "to": last, "attrs": attrs}
                item.clear()
    if not cars:
        raise ValueError("empty trip file")
    return cars, types


def matched(reference, candidate, translation):
    control = control_module()
    if reference.keys() != candidate.keys():
        raise ValueError("pair has different cars")
    for name, old in reference.items():
        new = candidate[name]
        if old["depart"] != new["depart"] or old["attrs"] != new["attrs"]:
            raise ValueError("pair has different departures or driver settings")
        if (control.new_name(old["from"], translation, False) != new["from"]
                or control.new_name(old["to"], translation, True) != new["to"]):
            raise ValueError("pair has different translated trip ends")


def prepare(root, seed, lock=None):
    root = Path(root)
    lock = lock or checked(root, allow_proof=True)
    if type(seed) is not int or seed not in SEEDS:
        raise ValueError("sequence seed must be one of 101 through 120; 42 and 7 are excluded")
    folder = root / f"seed_{seed}"
    manifest = folder / "pair.json"
    if manifest.exists():
        check_pair(folder, lock)
        return read(manifest)
    folder.mkdir(exist_ok=True)
    sync_dir(root)
    old_path = resolve(lock["inputs"]["full_F"])
    new_path = resolve(lock["inputs"]["full_D"])
    old, types = records(old_path)
    new, _ = records(new_path)
    if (len(old) != 87841 or old.keys() != new.keys()
            or any(old[c]["depart"] != new[c]["depart"] for c in old)):
        raise ValueError("full tables must contain the same 87,841 cars and departures")
    selected = set(random.Random(seed).sample(list(new), round(0.3 * len(new))))
    found = read(resolve(lock["inputs"]["translation"]))
    control = control_module()
    reference = {c: old[c] for c in old if c in selected}
    candidate = {c: {**row, "from": control.new_name(row["from"], found, False),
                           "to": control.new_name(row["to"], found, True)}
                 for c, row in reference.items()}
    matched(reference, candidate, found)
    if min(r["depart"] for r in reference.values()) != 0:
        raise ValueError("learner begin would differ from the frozen zero start")
    files = {}
    for side, cars in zip(SIDES, (reference, candidate)):
        tree = ET.Element("routes")
        for text in types:
            tree.append(ET.fromstring(text))
        for name, row in cars.items():
            ET.SubElement(tree, "trip", {"id": name, "depart": str(row["depart"]),
                "from": row["from"], "to": row["to"], **row["attrs"]})
        path = folder / f"{side}.trips.xml.gz"
        tmp = path.with_name(path.name + ".tmp")
        with open(tmp, "wb") as stream:
            with gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as zipped:
                ET.ElementTree(tree).write(zipped, encoding="utf-8", xml_declaration=True)
            stream.flush()
            import os
            os.fsync(stream.fileno())
        tmp.replace(path)
        files[path.name] = digest(path)
    proof = {"status": "VERIFIED", "source": "full trip tables; control.new_name",
             "seed": seed, "full_cars": len(old), "scheduled": len(selected),
             "same_ids": True, "same_departures": True, "translated_ends_match": True,
             "lock_sha256": digest(root / "lock.json"), "files": files}
    atomic(manifest, proof)
    print(json.dumps({k: v for k, v in proof.items() if k != "files"}), flush=True)
    return proof


def check_pair(folder, lock):
    folder = Path(folder)
    proof = read(folder / "pair.json")
    if (proof["seed"] not in SEEDS or type(proof["seed"]) is not int
            or folder.name != f"seed_{proof['seed']}"
            or proof["lock_sha256"] != digest(folder.parent / "lock.json")):
        raise ValueError("wrong or duplicated sequence seed, or changed lock")
    if set(proof["files"]) != {f"{s}.trips.xml.gz" for s in SIDES}:
        raise ValueError("missing pair inputs")
    for name, checksum in proof["files"].items():
        if digest(folder / name) != checksum:
            raise ValueError("trip file edited after preparation")
    a, types_a = records(folder / "F.trips.xml.gz")
    b, types_b = records(folder / "D.trips.xml.gz")
    if types_a != types_b or len(a) != proof["scheduled"] or len(a) != 26352:
        raise ValueError("wrong car count or driver definitions")
    matched(a, b, read(resolve(lock["inputs"]["translation"])))
    return proof


def defaults(data=None):
    data = Path(data).resolve() if data else Path.home() / "data"
    return {"net_F": data / "bench60/net.xml.gz", "net_D": data / "v25p/working.net.xml.gz",
            "full_F": data / "bench60/trips_100.rou.xml", "full_D": data / "v25p/routes.rou.xml",
            "translation": data / "v25p/old_to_new.json"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seed", type=int, choices=SEEDS)
    args = parser.parse_args()
    with writer(args.folder):
        lock = (checked(args.folder) if (args.folder / "lock.json").exists()
                else freeze(args.folder, defaults()))
        for seed in [args.seed] if args.seed else SEEDS:
            prepare(args.folder, seed, lock)


if __name__ == "__main__":
    main()
