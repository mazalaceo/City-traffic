"""Build every case before starting SUMO. Keep the checks beside their runs."""
import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

from shared import checks, runfiles, read, require, write
import plans
import journeys


def run_sumo(args, log):
    # Keep local file names in the recording options.
    args = [os.path.relpath(a) if os.path.isabs(a) else a for a in args]
    cmd = [runfiles.sumo_binary(), *args, "--threads", "1"]
    with log.open("w") as f:
        subprocess.run(cmd, check=True, stdout=f, stderr=f, timeout=1200)


def pin_drivers(folder, seed):
    """An omitted car must not give its speed draw to the next driver."""
    out = folder.parent
    state = out / f"drivers-{seed}.xml"
    if not state.exists():
        # Time zero, before insertion. Load even the trips due later.
        args = ["-n", str(out / "base.xml"), "-r", str(out / "scheduled.xml"),
                "--seed", str(seed), "--route-steps", "0", "--time-to-teleport", "-1",
                "--end", "1", "--save-state.times", "0", "--save-state.files", str(state),
                "--save-state.precision", "12"]
        run_sumo(args, state.with_suffix(".log"))
    cars = journeys.with_draws(folder, seed)
    path = folder / str(seed) / "drivers.xml"
    write(cars, path)
    return path


def simulate(folder, end):
    net = str(folder / "net.xml")
    routes = []
    missing = read(folder / "no-route.xml").find("vehicle") is not None
    dirs = []
    for seed in checks.SEEDS:
        d = folder / str(seed)
        d.mkdir()
        dirs.append(str(d))
        route = pin_drivers(folder, seed) if missing else folder / "cars.xml"
        routes.append([str(route)])
        args = runfiles.sumo_options(str(d), net, routes[-1], seed, end, teleport=-1)
        run_sumo(args + ["--vehroute-output.exit-times", "true",
                         "--vehroute-output.speedfactor", "true"], d / "console.txt")
        used = runfiles.options_used(d / "summary.xml")
        require(int(used["seed"]) == seed and used["time-to-teleport"] == "-1", "wrong run options")
        print(folder.name, seed, "SUMO complete", flush=True)
    return net, routes, dirs


def check_runs(folder, run, control):
    net, routes, dirs = run
    options = {}
    if control:
        base, cars, before = control
        options = dict(control_net=base, control_routes=cars, control_dirs=before)
    found = checks.run_all(net, routes, dirs, **options)
    results = {}
    with open(folder / "checks.txt", "w") as f:
        for item in found:
            title = item["check"]
            print(item["status"], title, *item["lines"], sep="\n", file=f)
            key, _, d = title.partition(" [")
            group = Path(d.rstrip("]")).name if d else "all"
            results.setdefault(group, {})[key] = item["status"]
            if key == "overlaps":
                results[group]["pairs"] = item["data"].get("overlaps")
            if key == "stuck cars":
                results[group]["fronts"] = item["data"].get("groups", [])
            if key == "gridlock":
                results[group]["rings"] = item["data"].get("rings", [])
            if key == "accounting":
                results[group]["counts"] = item["data"]
    results["overall"] = checks.overall(found)
    (folder / "checks.json").write_text(json.dumps(results, indent=2))
    print(folder.name, "shared checks", results["overall"], flush=True)


def experiment(net, routes, node, cases, out, end, routing_net=None):
    require(isinstance(cases, list) and cases, "need a list of variants")
    out.mkdir(parents=True)
    write(read(net), out / "base.xml")
    base = out / "base.xml"
    source = journeys.prepare(routes, base, end)
    write(source, out / "scheduled.xml")
    for case in cases:
        name = case["name"]
        require(re.fullmatch(r"[A-Za-z0-9_-]+", name), "invalid variant name")
        folder = out / name
        folder.mkdir()
        plans.make(base, node, case, folder)
        journeys.assign(source, folder, case, routing_net)
        journeys.verify(out / "scheduled.xml", folder, case)
    config = dict(node=node, cases=cases, end=end)
    if routing_net:
        with open(routing_net, "rb") as f:
            config["routing_sha256"] = hashlib.file_digest(f, "sha256").hexdigest()
    (out / "experiment.json").write_text(json.dumps(config, indent=2))
    control = None
    # Compare against the unchanged case even when it comes last in the list.
    def changed(case):
        return (out / case["name"] / "net.diff").stat().st_size != 0

    for case in sorted(cases, key=changed):
        folder = out / case["name"]
        if read(folder / "cars.xml").find("vehicle") is None:
            print(folder.name, "no route for any car", flush=True)
            continue
        run = simulate(folder, end)
        check_runs(folder, run, control)
        if not changed(case) and control is None:
            control = run
    from summary import report
    report(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("net", "routes", "variants", "out"):
        p.add_argument("--" + arg, type=Path, required=True)
    p.add_argument("--junction", required=True)
    p.add_argument("--end", type=int, required=True)
    p.add_argument("--routing-net", type=Path)
    a = p.parse_args()
    experiment(a.net, a.routes, a.junction, json.loads(a.variants.read_text()), a.out, a.end, a.routing_net)
