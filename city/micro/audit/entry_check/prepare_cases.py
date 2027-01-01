"""Call study builders with output paths confined to this audit."""

import argparse
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from measure_runs import HERE, ROOT, memory

MICRO = ROOT / "city/micro"
WORK = HERE / ".work"
WARN = ["--time-to-teleport", "-1", "--collision.action", "warn", "--collision.check-junctions", "true"]


def add(jobs, name, net, routes, end, options=WARN, seeds=(42, 43, 44), source=""):
    for seed in seeds:
        jobs.append(dict(name=name, net=os.path.relpath(net, ROOT), routes=str(routes.relative_to(ROOT)),
                         end=end, options=options, seed=seed, builder=source))


def write(path, root):
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="    ")
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def pilot(data, out, jobs):
    sys.path.insert(0, str(MICRO / "pilot"))
    import pilot_build
    import pilot_sim
    for kind, module in (("central_post", "junction"), ("ikh_mongol", "ikh_junction")):
        folder = MICRO / "pilot" / kind
        sys.path.insert(0, str(folder))
        junction = __import__(module)
        for case in ("base", "red2", "textbook", "smooth"):
            junction.ALL_RED = 2 if case in ("red2", "textbook") else 0
            dest = out / kind / case
            dest.mkdir(parents=True, exist_ok=True)
            net, _ = pilot_build.build(junction, str(folder), str(dest), "06-10")
            for seed in (42, 43, 44):
                route = dest / f"cars{seed}.xml"
                pilot_sim.write_routes(junction, str(route), pilot_sim.load_flows(folder), seed, 4500,
                                       driver=pilot_sim.DRIVER_SETS["textbook"] if case == "textbook" else {})
                options = WARN + ["--step-length", str(junction.STEP), "--lanechange.duration",
                                  str(junction.SMOOTH_SECONDS if case == "smooth" else junction.LANE_CHANGE_SECONDS)]
                add(jobs, f"pilot/{kind}/{case}", Path(net), route, 4500, options, (seed,), "pilot/pilot_build.py; pilot_sim.py")


def enebish(data, out, jobs):
    sys.path.insert(0, str(MICRO / "pilot/enebish"))
    import study
    study.schedule(data / "bench", out)
    for pct in study.LOADS:
        base = out / str(pct)
        end = int((base / "end.txt").read_text())
        for case in study.CASES:
            dest = base / case
            dest.mkdir(parents=True, exist_ok=True)
            study.network(dest, case)
            source = study.journeys.prepare(base / "scheduled.xml", dest / "net.xml", end)
            study.journeys.assign(source, dest, {"kind": "base"}, None)
            study.journeys.verify(base / "scheduled.xml", dest, {"kind": "base"})
            add(jobs, f"enebish/{pct}/{case}", dest / "net.xml", dest / "cars.xml", end,
                WARN + ["--step-length", str(study.C.STEP), "--lanechange.duration", str(study.C.LANE_CHANGE_SECONDS)],
                source="pilot/enebish/study.py:28-77")


def repair(data, out, jobs):
    sys.path.insert(0, str(MICRO / "network/junction_repair"))
    import cuts
    import drawing
    import alternatives
    import median
    import curve
    import join4
    cuts.prepare(data, out)
    drawing.prepare(out)
    alternatives.open_cases(out)
    # These are the study's two other published diagnostic constructions.
    curve.prepare(out)
    join4.prepare(out / "4")
    for place in cuts.PLACES:
        base = out / str(place) / "base"
        add(jobs, f"repair/{place}/base", base / "net.xml", base / "cars.xml", 3600,
            source="network/junction_repair/cuts.py:49-161")
        for case in ("trial", "wall", "reverse", "zipper", "early", "late", "mapped", "curve", "allow", "ban"):
            dest = out / str(place) / case
            if (dest / "net.xml").exists() and (dest / "cars.xml").exists():
                add(jobs, f"repair/{place}/{case}", dest / "net.xml", dest / "cars.xml", 3600,
                    source="network/junction_repair/drawing.py; alternatives.py")
    # Existing 25-percent median diagnostic, reproduced without changing its sample.
    import share
    for place, pair in median.PAIRS.items():
        sampled = out / "median_source" / str(place) / "base"
        share.prepare(out / str(place) / "base", sampled, 25)
        target = out / "median" / str(place)
        median.prepare(sampled, target, pair)
        for case in ("same", "joined"):
            dest = target / case
            add(jobs, f"median/{place}/{case}", dest / "net.xml", dest / "cars.xml", 3600,
                source="network/junction_repair/median.py:57-69; share.py:22-35")
        sys.path.insert(0, str(MICRO / "network/split_crossings"))
        import drawings
        pairs = drawings.chosen(MICRO / "network/split_crossings/pairs.csv",
                                [":".join(pair)])
        dest = target / "closed"
        dest.mkdir(parents=True, exist_ok=True)
        drawings.draw(sampled / "net.xml", dest / "net.xml", pairs, "closed")
        drawings.new_cars(sampled / "cars.xml", dest / "net.xml", pairs, "closed", dest / "cars.xml")
        add(jobs, f"median/{place}/closed", dest / "net.xml", dest / "cars.xml", 3600,
            source="network/split_crossings/drawings.py:87-121,186-231")


def short_links(data, out, jobs):
    import math
    sys.path.insert(0, str(MICRO / "network/short_links"))
    from common import Network, SITES, settings
    from trials import schedule
    net = Network(data / "v25p/working.net.xml.gz")
    for name, nodes in SITES.items():
        dest = out / name
        dest.mkdir(parents=True, exist_ok=True)
        path = dest / "net.xml"
        centre = net.coord("1653176512" if name == "sambuu" else next(n for n in nodes if n.startswith("cluster")))
        area = {n for n in net.nodes if not n.startswith(":") and math.dist(centre, net.coord(n)) <= 600}
        write(path, net.cut(area))
        route = dest / "cars.xml"
        source = data / "learned/N_s42/day_016"
        counts = schedule(source / "routes.rou.xml", Network(path), route)
        used = settings(source / "tripinfo.xml")
        add(jobs, f"short_links/{name}/today", path, route, float(used["end"]),
            WARN,
            tuple(int(used["seed"]) + offset for offset in (0, 1000, 2000)),
            "network/short_links/trials.py:103-133; drawing.py")
        for job in jobs[-3:]:
            job["source_schedule_counts"] = counts


def sambuu(data, out, jobs):
    sys.path.insert(0, str(MICRO / "variants/sambuu_left"))
    import study
    # Only PERMISSIVE had local published runs. Do not invent local alternatives.
    net = out / "net.xml"
    write(net, ET.parse(MICRO / "variants/sambuu_left/evidence/source.local.xml").getroot())
    for track in ("D", "N"):
        route = out / f"{track}.xml"
        study.schedule(data / f"learned/{track}_s42/day_016/routes.rou.xml", study.Network(net), route)
        add(jobs, f"sambuu/{track}/PERMISSIVE", net, route, 5399,
            ["--time-to-teleport", "300"], (42016, 43016, 44016),
            "variants/sambuu_left/study.py; short_links/trials.py:103-133")


def reported_lights(data, out, jobs):
    sys.path.insert(0, str(MICRO / "network/reported_lights"))
    import runner
    import patch
    area = runner.network_area(data / "v25p/working.net.xml.gz")
    source_net = data / "v25p/working.net.xml.gz"
    g = patch.geometry(source_net)
    nets = {"baseline": source_net}
    for case in runner.CASES:
        if case != "baseline":
            nets[case] = out / f"{case}.net.xml.gz"
            patch.patch(source_net, nets[case], case, g)
    for family in runner.FAMILIES:
        route = out / f"{family}.xml"
        source = data / "learned" / family / "day_016"
        cut_counts = runner.cut_visits(source, route, area)
        source_seed = int(runner.settings(source / "tripinfo.xml")["seed"])
        for case in runner.CASES:
            add(jobs, f"reported_lights/{family}/{case}", nets[case], route, 5399,
                ["--time-to-teleport", "300"], tuple(source_seed + k for k in (0, 1000, 2000)),
                "network/reported_lights/runner.py:133-185,230-241; patch.py:172")
            for job in jobs[-3:]:
                job["source_cut_counts"] = cut_counts
    from measure_runs import digest
    for job in jobs:
        job["gzip_reader_sha256"] = digest(HERE / "measure_reported.py")


def stands(data, out, jobs):
    sys.path.insert(0, str(MICRO / "learn/stands"))
    import validate
    net, route, end = validate.build_cutout(data, out)
    add(jobs, "stands/cutout/plain", net, route, end, ["--time-to-teleport", "300", "--precision", "17"],
        (42016, 43016, 44016), "learn/stands/validate.py:56-108")


def mapgap(data, out, jobs):
    os.environ["DATA"] = str(data)
    sys.path.insert(0, str(MICRO / "network/mapgap"))
    import routes
    routes.WORK = out
    import compare
    compare.WORK = out
    # This preparation reads only the study's existing lift list, not exam data.
    import shutil
    shutil.copyfile(MICRO / "network/mapgap/lifts.csv", out / "lifts.csv")
    previous = Path.cwd()
    os.chdir(out)
    try:
        compare.prepare()
        import cuts
        cuts.WORK = out
        cuts.prepare()
    finally:
        os.chdir(previous)
    for label in cuts.CASES:
        for case in ("frozen", "new"):
            add(jobs, f"mapgap/{label}/{case}", out / label / f"{case}.net.xml",
                out / label / f"{case}.rou.xml", 5400, source="network/mapgap/cuts.py:131-206")


def lane_counts(data, out, jobs):
    import gzip
    import shutil
    sys.path.insert(0, str(MICRO / "network/lane_counts"))
    import common
    import local_redraw
    import local_checks
    import local_runs
    import local_visits
    import local_positions
    import local_candidates
    import local_admit
    import local_review
    source = MICRO / "network/lane_counts"
    (out / "evidence").mkdir(exist_ok=True)
    for filename in ("round6_area.json", "local_run_verdict.json"):
        shutil.copyfile(source / "evidence" / filename, out / "evidence" / filename)
    for module in list(sys.modules.values()):
        path = getattr(module, "__file__", None)
        if path and Path(path).is_relative_to(source):
            if hasattr(module, "HERE"):
                module.HERE = out
            if hasattr(module, "WORK"):
                module.WORK = out
            if hasattr(module, "DATA"):
                module.DATA = data
            if hasattr(module, "SOURCE"):
                module.SOURCE = data / "v25p/working.net.xml.gz"
    area, _ = local_redraw.extract()
    local_checks.main()
    for demand in ("D_s42", "N_s42"):
        local_runs.routes(demand, area)
    local_positions.audit()
    for case in ("two", "flare"):
        local_candidates.build(case)
        gate = local_admit.check(case)
        if not gate["admitted"]:
            raise ValueError("Original static gate failed: " + case)
    # Recreate final positions from actual component lengths, as checked in the review.
    from old_method import flare
    for demand in ("D_s42", "N_s42"):
        tree = ET.parse(out / f"{demand}.control.rou.xml")
        roads = {e.get("id"): e for e in ET.parse(out / "flare.net.xml").getroot().findall("edge")}
        cut = float(roads[flare.PREVIOUS].find("lane").get("length"))
        for car in tree.getroot().findall("vehicle"):
            line = car.find("route").get("edges").split()
            expanded = [piece for edge in line for piece in ([edge, flare.TAIL] if edge == flare.PREVIOUS else [edge])]
            for field, edge, first in (("departPos", line[0], True), ("arrivalPos", line[-1], False)):
                value = car.get(field, "")
                if edge != flare.PREVIOUS or not value.replace(".", "", 1).isdigit():
                    continue
                pos = float(value)
                if first and pos >= cut:
                    expanded = expanded[1:]
                    car.set(field, str(pos - cut))
                elif not first and pos <= cut:
                    expanded = expanded[:-1]
                elif not first:
                    car.set(field, str(pos - cut))
            car.find("route").set("edges", " ".join(expanded))
        tree.write(out / f"{demand}.flare.rou.xml", encoding="utf-8")
    local_review.position_review()
    for demand in ("D_s42", "N_s42"):
        for case in ("before", "control", "two", "flare"):
            suffix = "" if case == "before" else ".flare" if case == "flare" else ".control"
            add(jobs, f"lane_counts/{demand}/{case}", out / f"{case}.net.xml",
                out / f"{demand}{suffix}.rou.xml", 5399, WARN + ["--route-steps", "0"],
                (42016, 42017, 42018), "network/lane_counts/local_runs.py; local_review.py")


def variants(data, out, jobs):
    sys.path.insert(0, str(MICRO / "variants"))
    import examples
    import journeys
    import plans

    def prepare(net, routes, node, cases, dest, end, routing_net=None):
        dest.mkdir(parents=True, exist_ok=True)
        source = journeys.prepare(routes, net, end)
        scheduled = dest / "scheduled.xml"
        examples.write(source, scheduled)
        for case in cases:
            folder = dest / case["name"]
            folder.mkdir(parents=True, exist_ok=True)
            plans.make(net, node, case, folder)
            journeys.assign(source, folder, case, routing_net)
            journeys.verify(scheduled, folder, case)
            if examples.read(folder / "no-route.xml").find("vehicle") is not None:
                raise ValueError("Unroutable vehicles need original pinned driver procedure")
            group = "place" if dest.name == "study" else dest.name
            add(jobs, f"variants/{group}/{case['name']}", folder / "net.xml", folder / "cars.xml", end,
                source="variants/examples.py:31-112; plans.py; journeys.py")

    examples.experiment = prepare
    full = data / "bench/net.xml.gz"
    seconds = {e.get("id"): float(e[0].get("length")) / float(e[0].get("speed"))
               for e in examples.read(full).findall("edge") if e.get("from")}
    for kind in ("place", "corridor"):
        dest = out / kind
        dest.mkdir(parents=True, exist_ok=True)
        getattr(examples, kind)(data / "bench", dest, seconds)


def lane_continuity(data, out, jobs):
    sys.path.insert(0, str(MICRO / "network/lane_continuity"))
    import prepare
    import patches
    prepare.prepare(data / "v24", out)
    for site in patches.CHANGES:
        dest = out / str(site)
        patches.build(site, dest)
        for case in ("before", "after"):
            add(jobs, f"lane_continuity/{site}/{case}", dest / f"{case}.net.xml", dest / "cars.rou.xml", 3600,
                source="network/lane_continuity/prepare.py:66-150; patches.py:178-193")


def repair_shares(data, out, jobs):
    sys.path.insert(0, str(MICRO / "network/junction_repair"))
    import share
    for place, percent in ((1, 25), (2, 25), (6, 25), (8, 25), (10, 75), (11, 50)):
        for case in (("base", "trial") if place in (8, 10, 11) else ("base",)):
            dest = out / str(place) / case
            share.prepare(WORK / "repair" / str(place) / case, dest, percent)
            add(jobs, f"repair_shares/{place}_{percent}/{case}", dest / "net.xml", dest / "cars.xml", 3600,
                source="network/junction_repair/share.py:22-35; RESULTS_v25p.md:37-44")


def split_road(data, out, jobs):
    sys.path.insert(0, str(MICRO / "network/mapgap"))
    import lift_measure
    for cycle in (120, 200):
        for cuts in (0, 1, 4, 9):
            for streets in ((False, True) if cuts else (False,)):
                dest = out / f"{cycle}_{cuts}_{int(streets)}"
                dest.mkdir(parents=True, exist_ok=True)
                route = lift_measure.build(dest, cuts, streets)
                tree = ET.parse(dest / "net.xml")
                light = tree.getroot().find("tlLogic")
                index = next(int(c.get("linkIndex")) for c in tree.getroot().findall("connection")
                             if c.get("tl") and c.get("from").startswith("e") and c.get("to") == "end")
                width = len(light[0].get("state"))
                state = "".join("G" if i == index else "r" for i in range(width))
                additional = ET.Element("additional")
                programme = ET.SubElement(additional, "tlLogic", id=light.get("id"), type="static",
                                          programID="slow", offset="0")
                ET.SubElement(programme, "phase", duration="4", state=state)
                ET.SubElement(programme, "phase", duration=str(cycle - 4), state="r" * width)
                write(dest / "add.xml", additional)
                root = ET.Element("routes")
                for i in range(lift_measure.CARS):
                    car = ET.SubElement(root, "vehicle", id=f"c{i}", depart=str(3 * i))
                    ET.SubElement(car, "route", edges=route)
                write(dest / "cars.xml", root)
                add(jobs, f"split_road/{cycle}/cuts{cuts}_side{int(streets)}", dest / "net.xml", dest / "cars.xml", 3600,
                    ["--time-to-teleport", "300", "-a", os.path.relpath(dest / "add.xml", ROOT)],
                    source="network/mapgap/lift_measure.py:19-55")
                from measure_runs import digest
                for job in jobs[-3:]:
                    job["additional_sha256"] = {os.path.relpath(dest / "add.xml", ROOT): digest(dest / "add.xml")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("pilot", "enebish", "repair", "short_links", "sambuu", "reported_lights", "stands", "mapgap", "lane_counts", "variants", "lane_continuity", "repair_shares", "split_road"))
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    out = WORK / args.kind
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    memory()
    globals()[args.kind](args.data, out, jobs)
    from measure_runs import digest
    sources = {str(Path(module.__file__).relative_to(ROOT)): digest(module.__file__)
               for module in list(sys.modules.values()) if getattr(module, "__file__", None)
               and str(module.__file__).endswith(".py") and Path(module.__file__).is_relative_to(MICRO)}
    for job in jobs:
        job["source_code_sha256"] = sources
    inputs = {ROOT / job[field] for job in jobs for field in ("net", "routes")}
    inputs.update(ROOT / path for job in jobs for path in job.get("additional_sha256", {}))
    for path in inputs:
        if path.resolve().is_relative_to(HERE):
            with path.open("rb") as stream:
                os.fsync(stream.fileno())
            parent = path.parent
            while parent == HERE or HERE in parent.parents:
                directory = os.open(parent, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
                parent = parent.parent
    path = WORK / f"{args.kind}.json"
    part = path.with_suffix(".json.part")
    with part.open("w") as stream:
        stream.write(json.dumps(jobs, indent=1, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    part.replace(path)
    directory = os.open(WORK, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    print("VERIFIED prepared", args.kind, len(jobs), "runs", flush=True)


if __name__ == "__main__":
    main()
