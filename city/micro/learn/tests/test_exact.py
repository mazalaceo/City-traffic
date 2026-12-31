"""SOFTWARE TEST. Compare every day with the unmodified learner under SUMO 1.29."""
import hashlib
import json

import numpy as np
import pytest

import learn_maps as tiny


def fingerprint(folder):
    """Include ordered plans, every non-clock field and all arrays, including tomorrow's choice."""
    digest = hashlib.sha256()
    for row in tiny.day_lines(folder):
        del row["sumo_s"], row["total_s"]
        digest.update(json.dumps(row, sort_keys=True).encode())
        digest.update((folder / f"day_{row['day']:03d}" / "routes.rou.xml").read_bytes())
    with np.load(folder / "state.npz") as state:
        for key in sorted(set(state.files) - {"meta"}):
            a = state[key]
            digest.update(str((key, a.dtype.str, a.shape)).encode())
            digest.update(a.tobytes())
    return digest.hexdigest()


# VERIFIED reference values from revision 308e126.
REFERENCE = {
    1: "d5fd9e54121a2c478d39fb9a31138fe09a99a0efe4cfe6058a27ffc8de5b722b",
    2: "7db1a82e39eb5a6b8eb477b955675807597ad83d9950d733281df24d9003fd35",
    3: "acbe290ad14a160ace86d6fe11d1e9dd67b063a88545c50a2a4bb12d1cbdafa4",
}


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_same_as_original(tmp_path, seed):
    net = tiny.build(tmp_path, "two", tiny.ENDS + tiny.SHORT + tiny.LONG, lights={"m": (20, 40)})
    trips = tiny.demand(tmp_path)
    tiny.learn(tmp_path, "run", net, trips, 3, seed=seed, keep_raw_days=3, end_s=950)
    result = fingerprint(tmp_path / "run")
    assert result == REFERENCE[seed]


def test_queue_order_including_ties():
    import paths

    rng = np.random.default_rng(12)
    values = rng.integers(0, 8, 500).astype(float)
    costs = np.empty(len(values))
    roads = np.empty(len(values), np.int64)
    for i, value in enumerate(values):
        paths.push(costs, roads, i, value, i)
    order = [paths.pop(costs, roads, size) for size in range(len(values), 0, -1)]
    assert order == sorted(range(len(values)), key=lambda i: (values[i], i))


def test_smaller_edge_file_same_times(tmp_path):
    """Compare the compact measurement with SUMO's full output for the same plans."""
    import xml.etree.ElementTree as ET
    import simulate

    net = tiny.build(tmp_path, "two", tiny.ENDS + tiny.SHORT + tiny.LONG, lights={"m": (20, 40)})
    trips = tiny.demand(tmp_path)
    learner = tiny.learn(tmp_path, "compact", net, trips, 1, end_s=950)
    compact = tmp_path / "compact" / "day_001"
    full = tmp_path / "full"
    full.mkdir()
    cfg = learner.cfg
    cmd = simulate.sumo_command(net, compact / "routes.rou.xml", full, learner.begin, learner.end,
                                cfg["slice_s"], learner.summaries[0]["sim_seed"], cfg["time_to_teleport_s"])
    measure = full / "measure.add.xml"
    tree = ET.parse(measure)
    del tree.find("edgeData").attrib["writeAttributes"]
    tree.write(measure)
    simulate.run_sumo(cmd, full)

    def times(folder):
        return simulate.read_edge_times(folder / "edges.xml", learner.graph, learner.begin, cfg["slice_s"],
                                        learner.n_slices, cfg["min_speed_ms"])

    assert (compact / "edges.xml").stat().st_size < (full / "edges.xml").stat().st_size
    assert times(compact).tobytes() == times(full).tobytes()
