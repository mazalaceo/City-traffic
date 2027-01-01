"""Exact unchanged-map prefixes, recording only selected local windows."""

import argparse
from collections import defaultdict
import gzip
import json
import os
from pathlib import Path
import subprocess
import time
import xml.etree.ElementTree as ET

from diagnose import HERE, checksum, events, settings, write_json

SUMO = "/usr/local/lib/python3.13/site-packages/sumo/bin/sumo"


def local_lanes(net, group):
    edges, internal = {}, defaultdict(set)
    with gzip.open(net, "rb") as stream:
        for _, item in ET.iterparse(stream):
            if item.tag == "edge":
                eid = item.get("id")
                if eid.startswith(":"):
                    internal[eid[1:].rsplit("_", 1)[0]].update(l.get("id") for l in item.findall("lane"))
                else:
                    edges[eid] = (item.get("from"), item.get("to"), [l.get("id") for l in item.findall("lane")])
                item.clear()
            elif item.tag in ("junction", "connection", "tlLogic"):
                item.clear()
    selected = {e for e, (a, b, _) in edges.items() if a in group or b in group}
    for _ in range(2):
        upstream = {edges[e][0] for e in selected}
        downstream = {edges[e][1] for e in selected}
        selected |= {e for e, (a, b, _) in edges.items() if b in upstream or a in downstream}
    nodes = {n for e in selected for n in edges[e][:2]}
    return sorted({lane for e in selected for lane in edges[e][2]} |
                  {lane for n in nodes for lane in internal[n]})


def command(data, manifest, folder):
    opts = manifest["options"]
    # Preserve devices: creating output devices can consume the simulator's dice.
    args = [SUMO, "-n", str(data / "v25p/working.net.xml.gz"), "-r", str(data / manifest["route"])]
    for key, value in opts.items():
        args.extend(["--" + key, value])
    args += ["--threads", "1", "--log", str(folder / "sumo.log")]
    source_opts = settings(data / manifest["source"] / "tripinfo.xml")
    if manifest["devices"]["tripinfo"]:
        args += ["--tripinfo-output", os.devnull]
    if manifest["devices"]["vehroute"]:
        args += ["--vehroute-output", os.devnull]
    if manifest["devices"]["measure"]:
        original = data / manifest["route"]
        original = original.parent / Path(source_opts["additional-files"]).name
        tree = ET.parse(original)
        for child in tree.getroot():
            if "file" in child.attrib:
                child.set("file", os.devnull)
        tree.write(folder / "measure.add.xml", encoding="unicode")
        args += ["--additional-files", str(folder / "measure.add.xml")]
    return args


def validate_prefix(original, repeated, stop):
    expected = [e for e in original if e["time"] < stop]
    actual = [e for e in repeated if e["time"] < stop]
    mismatch = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b), None)
    return dict(passed=expected == actual, expected=len(expected), actual=len(actual),
                first_mismatch=mismatch, empty_prefix=not expected, expected_events=expected, actual_events=actual)


def replay(data, rid, windows, manifest, lanes_by_place, facts, output):
    folder = output.resolve() / rid.replace("/", "_")
    folder.mkdir(parents=True, exist_ok=True)
    source_events = events(data / manifest["source"] / "sumo.log")
    stop = max(w["stop"] for w in windows)
    if source_events and not any(e["time"] < stop for e in source_events):
        stop = max(stop, source_events[0]["time"] + 1)
    fingerprint = dict(net=checksum(data / "v25p/working.net.xml.gz"),
                       routes=checksum(data / manifest["route"]), source_log=checksum(data / manifest["source"] / "sumo.log"),
                       source_options=settings(data / manifest["source"] / "tripinfo.xml"),
                       probe=checksum(HERE / "probe"), windows=windows,
                       lanes={p:lanes_by_place[p] for p in {w["place"] for w in windows}})
    # Source headers contain obsolete paths: retain only their checksum in evidence.
    additional = fingerprint["source_options"].get("additional-files")
    fingerprint["additional"] = (checksum((data / manifest["route"]).parent / Path(additional).name)
                                 if additional else None)
    fingerprint["runner"] = checksum(Path(__file__))
    fingerprint["source_options"] = checksum(data / manifest["source"] / "tripinfo.xml")
    route_key = "/".join(Path(manifest["route"]).parts[-3:-1])
    frozen = json.loads((HERE / "evidence/route_checks.json").read_text())[route_key]
    require_frozen_routes(fingerprint["routes"], frozen)
    if (folder / "validation.json").exists():
        result = json.loads((folder / "validation.json").read_text())
        require_current_cache(result, fingerprint)
        if result["passed"] and result["stop"] >= stop:
            require_current_outputs(folder,result)
            print(rid, "already validated", flush=True)
            return
        if not result["passed"]:
            raise ValueError("A failed replay must be investigated before repeating")
        write_json(folder / "initial_validation.json", result)
    args = command(data, manifest, folder.relative_to(Path.cwd()))
    args += ["--no-step-log", "true"]
    active = {w["place"] for w in windows}
    window_text = "".join(f"{w['place']} {w['start']} {w['stop']}\n" for w in windows)
    if stop > max(w["stop"] for w in windows):
        # No lanes belong to this final marker: it extends validation, not recording.
        window_text += f"validation {stop} {stop}\n"
    (folder / "windows.txt").write_text(window_text)
    lines = [f"lane {p} {l}\n" for p in sorted(active) for l in lanes_by_place[p]]
    lines += [f"light {p} {l}\n" for p in sorted(active) for l in facts["places"][p]["lights"]]
    (folder / "lanes.txt").write_text("".join(lines))
    begun = time.monotonic()
    with (folder / "console.txt").open("w") as console:
        completed = subprocess.run([str(HERE / "probe"), str(folder), *args], stdout=console,
                                   stderr=subprocess.STDOUT, timeout=1190)
    if completed.returncode:
        raise RuntimeError(f"Probe failed with code {completed.returncode}; see {folder.name}/console.txt")
    result = validate_prefix(source_events, events(folder / "sumo.log"), stop)
    result.update(input_fingerprint=fingerprint,
                  output_hashes={name:checksum(folder / name) for name in ("sumo.log","trace.jsonl.gz")},
                  id=rid, stop=stop, seconds=round(time.monotonic() - begun, 3), windows=windows,
                  net_sha256=checksum(data / "v25p/working.net.xml.gz"), seed=manifest["seed"],
                  command=args, status="VERIFIED SOFTWARE TEST")
    write_json(folder / "validation.json", result)
    print(rid, "PASS" if result["passed"] else "FAIL", result["actual"], "/", result["expected"],
          "lift events;", result["seconds"], "seconds", flush=True)
    if not result["passed"]:
        raise ValueError("Replay lift sequence differs; no causal conclusions permitted")


def require_current_cache(result, fingerprint):
    if result.get("input_fingerprint") != fingerprint:
        raise ValueError("Stale or legacy replay cache; use a new --output-dir")


def require_frozen_routes(route_hash, frozen):
    if route_hash != frozen["sha256"] or not 0 < frozen["vehicles"] <= 26352:
        raise ValueError("Routes changed or exceed the permitted 30 percent sample")


def require_current_outputs(folder, result):
    for name in ("sumo.log", "trace.jsonl.gz"):
        path = folder / name
        if not path.exists() or checksum(path) != result.get("output_hashes",{}).get(name):
            raise ValueError("Replay output changed or lacks a checksum; use a new --output-dir")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--only", help="Optional exact family/folder identifier")
    parser.add_argument("--output-dir", type=Path, default=HERE / "evidence/replays")
    args = parser.parse_args()
    out = HERE / "evidence"
    facts = json.loads((out / "facts.json").read_text())
    sources = json.loads((out / "sources.json").read_text())
    cases = json.loads((out / "cases.json").read_text())
    lanes = {p: local_lanes(args.data / "v25p/working.net.xml.gz", group) for p, group in facts["groups"].items()}
    write_json(out / "recorded_lanes.json", lanes)
    jobs = defaultdict(list)
    for case in cases:
        jobs[case["id"]].append(case)
    for rid, windows in jobs.items():
        if args.only is None or rid == args.only:
            replay(args.data, rid, windows, sources[rid], lanes, facts, args.output_dir)


if __name__ == "__main__":
    main()
