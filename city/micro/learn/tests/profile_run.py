"""SOFTWARE TEST. Sample v24 once, then time one morning per new output folder."""
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path
from time import perf_counter, process_time


def sample(source, target):
    """For the v24 inline routes, keep every 19th vehicle, starting with the first."""
    n = 0
    with target.open("xb") as f:
        f.write(b"<routes>\n")
        for _, el in ET.iterparse(source):
            if el.tag == "vehicle":
                if n % 19 == 0:
                    f.write(ET.tostring(el))
                n += 1
                el.clear()
            elif el.tag == "vType":
                f.write(ET.tostring(el))
        f.write(b"</routes>\n")
    print(n, (n + 18) // 19)


def wrap(obj, key):
    fn = getattr(obj, key)

    def measure(*args, **kw):
        t = perf_counter()
        result = fn(*args, **kw)
        print(key, round(perf_counter() - t, 3), flush=True)
        return result

    setattr(obj, key, measure)


def replay(morning):
    """Time the learner alone with previously recorded SUMO outputs for these exact plans."""
    def use_recording(cmd, day_dir):
        plans = "routes.rou.xml"
        if (day_dir / plans).read_bytes() != (morning / plans).read_bytes():
            raise ValueError("different plans, cannot replay")
        for name in ("edges.xml", "tripinfo.xml", "vehroute.xml", "sumo.log"):
            (day_dir / name).symlink_to((morning / name).resolve(strict=True))
        return 0.0

    return use_recording


def profile(out, net, recording, check_all=False):
    out.mkdir()
    start, cpu = perf_counter(), process_time()
    from test_exact import fingerprint
    import learning
    import simulate
    from paths import Router
    from roadgraph import RoadGraph

    if check_all:
        import paths
        paths.CHECK_DRIVERS = learning.DEFAULTS["gap_sample"]
        print("Check every gap driver")
    if recording:
        print("REPLAY only", recording)
        simulate.run_sumo = replay(recording)
    for key in ("__init__", "_build_connections", "_build_opposites", "arc_times"):
        wrap(RoadGraph, key)
    for key in ("read_trips", "write_routes", "run_sumo", "read_tripinfo", "read_vehroutes", "read_edge_times"):
        wrap(simulate, key)
    for key in ("quality", "choose", "save", "fill_missing_routes"):
        wrap(learning.Learner, key)
    wrap(Router, "best")
    cfg = learning.load_config(dict(net=net, trips=out.parent / "sample.xml", days=1))
    learner = learning.Learner(cfg, out)
    t, c = perf_counter(), process_time()
    print("startup", round(t - start, 3), "CPU", round(c - cpu, 3), learner.graph.n_road, learner.n, flush=True)
    row = learner.run_day()
    print("day", round(perf_counter() - t, 3), "CPU", round(process_time() - c, 3))
    print(row)
    print(learning.describe(learner.diagnostics[-1]))
    for name in ["edges.xml", "tripinfo.xml", "vehroute.xml"]:
        print(name, (out / "day_001" / name).stat().st_size)
    print("digest", fingerprint(out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="v24 directory", type=Path)
    parser.add_argument("out", help="new run folder, or parent folder for --sample", type=Path)
    parser.add_argument("--sample", action="store_true")
    parser.add_argument("--replay", type=Path, help="previous day_001 folder for offline timing")
    parser.add_argument("--check-all", action="store_true", help="time search checks for the full gap sample")
    args = parser.parse_args()
    if args.sample:
        sample(args.source / "routes.rou.xml", args.out / "sample.xml")
    else:
        profile(args.out, args.source / "working.net.xml.gz", args.replay, args.check_all)
