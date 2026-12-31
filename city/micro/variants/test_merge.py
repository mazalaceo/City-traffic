"""ASSUMED small merge and a check of the real corridor builder's three rules."""
import json
import runpy
from pathlib import Path

from shared import MICRO, read, write
import plans


def test_merge_on_either_arm(tmp_path):
    tiny = runpy.run_path(str(MICRO / "checks/tests/conftest.py"))
    nodes = {"a": (0, 30), "b": (0, -30), "j": (100, 0), "end": (200, 0)}
    edges = [("A", "a", "j", 1), ("B", "b", "j", 1), ("out", "j", "end", 1)]
    path = Path(tiny["build"](tmp_path, nodes, edges))
    for arm in ("A", "B"):
        plans.make(path, "j", {"kind": "merge", "yield": arm}, tmp_path)
        net = read(tmp_path / "net.xml")
        states = {c.get("from"): c.get("state") for c in plans.connections(net, "j")}
        assert states[arm] == "m" and set(states.values()) == {"m", "M"}
    plans.make(path, "j", {"kind": "merge", "zipper": True}, tmp_path)
    assert plans.junction(read(tmp_path / "net.xml"), "j").get("type") == "zipper"


def test_matches_pilot_rules(tmp_path):
    from examples import pilot
    node = pilot.C.MERGE_NODE
    cases = json.loads(Path(__file__).with_name("merges.json").read_text())
    base = tmp_path / "base.xml"

    def rules(root):
        requests = [r.attrib for r in plans.junction(root, node).findall("request")]
        return requests, {plans.move(c): c.get("state") for c in plans.connections(root, node)}

    for case in cases:
        name = case["name"]
        reference, _ = pilot.build.build(str(tmp_path / name), merge=name)
        if name == "M1":
            write(read(reference), base)
        plans.make(base, node, case, tmp_path)
        assert rules(read(reference)) == rules(read(tmp_path / "net.xml"))
        changes = json.loads((tmp_path / "changes.json").read_text())
        assert changes == ({} if name == "M1" else {"junctions whose right of way changed": [node]})
