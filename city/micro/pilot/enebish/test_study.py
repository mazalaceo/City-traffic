"""SOFTWARE TEST. Only the corridor files and small examples."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study
from study import run, read, summary, C


def test_limits():
    edges = read(study.HERE / "edges.edg.xml")
    before = {e.get("id"): e.get("speed") for e in edges.findall("edge")}
    run.build.correct_limits(edges)
    changed = {e.get("id") for e in edges.findall("edge") if e.get("speed") != before[e.get("id")]}
    assert changed == {"134370583", "198492220", "32297473", "356298483#0", "356298483#1", "356298483#2"}
    assert all(e.get("speed") == "16.67" for e in edges.findall("edge") if e.get("id") in changed)
    edge = ET.SubElement(edges, "edge", type="highway.tertiary_link", speed="22.22")
    run.build.correct_limits(edges)
    assert edge.get("speed") == "16.67"


def test_effective_speed_only(tmp_path):
    for name in ("base", "old"):
        study.network(tmp_path / name, name)
    new, old = (read(tmp_path / name / "net.xml") for name in ("base", "old"))
    changes = {}
    for a, b in zip(new.iter("lane"), old.iter("lane"), strict=True):
        if a.get("speed") != b.get("speed"):
            changes[a.get("id")] = a.get("speed"), b.get("speed")
            a.set("speed", b.get("speed"))
    assert {k for k in changes if not k.startswith(":")} == {"134370583_0", "134370583_1"}
    assert all(v == ("16.67", "27.78") for k, v in changes.items() if not k.startswith(":"))
    assert ET.tostring(new) == ET.tostring(old)


def test_scenarios(tmp_path):
    def programs(case):
        study.network(tmp_path / case, case)
        net = read(tmp_path / case / "net.xml")
        plans = {}
        for light in net.findall("tlLogic"):
            phases = [(int(p.get("duration")), p.get("state")) for p in light]
            assert sum(t for t, _ in phases) == 135
            plans[light.get("id")] = phases
            net.remove(light)
        return plans, ET.tostring(net)

    first, base = programs("base")
    other, same = programs("straightFirst")
    assert base == same
    assert other["J2"] == first["J2"]
    a = first["J1"]
    assert other["J1"] == a[2:4] + a[:2] + a[4:]
    assert a[0][0] == 25 and a[2][0] == 50
    red, same = programs("red2")
    assert base == same
    for light in C.LIGHTS:
        assert [t for t, s in red[light] if set(s) == {"r"}] == [2] * len(C.PHASES[light])
        assert [s for _, s in red[light] if set(s) != {"r"}] == [s for _, s in first[light]]
    split, same = programs("split2")
    assert base == same and split["J1"] == first["J1"]
    greens = [s for _, s in split["J2"] if "y" not in s]
    assert len(greens) == 3 and not any(a == b == "G" for a, b in zip(greens[1], greens[2]))
    assert C.ALL_RED == 0 and len(C.PHASES["J2"]) == 2


def test_last_half_step(tmp_path):
    (tmp_path / "summary.xml").write_text('<!-- <step-length value="0.5"/> -->')
    car = '<vehicle id="a" x="0" y="0" angle="0" speed="0" lane=":j_1_0" pos="3"/>'
    (tmp_path / "fcd.xml").write_text('<fcd-export>\n<timestep time="0"/>\n'
                                      f'<timestep time="1.5">\n{car}\n</timestep>\n</fcd-export>\n')
    assert summary.still_inside(tmp_path, 2, {"a"}) == {"a"}
    with pytest.raises(ValueError, match="missing final"):
        summary.still_inside(tmp_path, 3, {"a"})
