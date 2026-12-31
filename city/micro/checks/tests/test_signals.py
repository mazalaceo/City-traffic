import gzip
import subprocess

import pytest

import runfiles
from conftest import build, cross_roads, set_program
from netfile import Net
from signals import SignalConflict, build_state, find_conflicts, fix_network, safe_priorities


def sumo_warnings(net):
    return subprocess.run([runfiles.sumo_binary(), "-n", str(net), "--end", "1", "--no-step-log", "true"],
                          capture_output=True, text=True).stderr


def errors(net):
    return [f for f in find_conflicts(net) if f["severity"] == "error"]


def kinds(net, severity="error"):
    return {f["kind"] for f in find_conflicts(net) if f["severity"] == severity}


def links_by_road(net, tl="C"):
    return {(k["frm"], k["to"], k["from_lane"][-1]): k for k in Net(net).links_of(tl)}


def state_with(net, letters, tl="C"):
    """letters = {(from, to): letter}; everything else red."""
    links = Net(net).links_of(tl)
    n = max(k["li"] for k in links) + 1
    out = ["r"] * n
    for k in links:
        out[k["li"]] = letters.get((k["frm"], k["to"]), "r")
    return "".join(out)


# ---------------- the merge fault, rebuilt from nothing --------------------------------------------

def added_lane_net(folder):
    """A road with one straight lane got a second straight lane, but the road ahead still has one lane."""
    nodes = {"C": (0, 0, 'type="traffic_light"'), "w": (-200, 0), "e": (200, 0), "s": (0, -200), "n": (0, 200)}
    edges = [("wc", "w", "C", 2), ("ce", "C", "e", 1), ("sc", "s", "C", 1), ("cn", "C", "n", 1)]
    return build(folder, nodes, edges, [("wc", "ce", 0, 0), ("wc", "ce", 1, 0), ("sc", "cn", 0, 0)])


def test_netconvert_own_merge_is_clean(tmp_path):
    net = added_lane_net(tmp_path)
    assert errors(net) == []
    assert "Unsafe green" not in sumo_warnings(net)


def test_naive_green_on_added_lane_is_found_and_fixed(tmp_path):
    good = added_lane_net(tmp_path)
    links = Net(good).links_of("C")
    n = max(k["li"] for k in links) + 1
    both = "".join("G" if k["frm"] == "wc" else "r" for k in sorted(links, key=lambda k: k["li"]))
    other = "".join("G" if k["frm"] == "sc" else "r" for k in sorted(links, key=lambda k: k["li"]))
    assert len(both) == n
    bad = set_program(good, tmp_path / "bad.net.xml", "C",
                      [(30, both), (3, both.replace("G", "y")), (30, other), (3, other.replace("G", "y"))])
    assert kinds(bad) == {"same-lane"}
    assert "Unsafe green" in sumo_warnings(bad)                     # SUMO agrees

    out = tmp_path / "fixed.net.xml.gz"
    done = fix_network(bad, out)
    assert done["refused"] == {} and len(done["changes"]) == 1
    change = done["changes"][0]
    differ = [(i, a, b) for i, (a, b) in enumerate(zip(change["before"], change["after"])) if a != b]
    right_lane = next(k for k in links if k["from_lane"] == "wc_0")
    assert differ == [(right_lane["li"], "G", "g")]                 # only the lane that must squeeze in
    built = build_state(bad, "C", [("wc", "ce")])                   # the builder agrees
    assert built[right_lane["li"]] == "g" and built.count("G") == 1
    assert errors(out) == [] and "Unsafe green" not in sumo_warnings(out)
    # nothing but the state strings differs
    before, after = open(bad).read().split("\n"), gzip.open(out, "rt").read().split("\n")
    assert len(before) == len(after)
    assert all("state=" in a for a, b in zip(before, after) if a != b)


# ---------------- other faults ----------------------------------------------------------------------

def test_netconvert_cross_roads_has_no_errors(tmp_path):
    for lanes in (1, 3):
        net = cross_roads(tmp_path, lanes, name=f"l{lanes}")
        assert errors(net) == []
        parsed = Net(net)
        assert all(k["request"] is not None for k in parsed.links)
    assert any(len(k["chain"]) == 2 for k in parsed.links)          # split (two-step) turns are read too


def test_crossing_straights_both_green(tmp_path):
    net = cross_roads(tmp_path)
    crossing = state_with(net, {("w_in", "e_out"): "G", ("s_in", "n_out"): "G"})
    bad = set_program(net, tmp_path / "bad.net.xml", "C", [(30, crossing), (3, "r" * len(crossing))])
    assert "crossing-straights" in kinds(bad)
    with pytest.raises(SignalConflict):
        build_state(bad, "C", [("w_in", "e_out"), ("s_in", "n_out")])
    assert fix_network(bad, tmp_path / "out.net.xml")["refused"]     # no 'g' can repair this


def test_left_turn_yields_to_oncoming(tmp_path):
    net = cross_roads(tmp_path)
    allowed = [("w_in", "n_out"), ("e_in", "w_out"), ("w_in", "e_out")]
    state = safe_priorities(net, {"C": [allowed]})["C"][0]
    links = links_by_road(net)
    assert state[links[("w_in", "n_out", "0")]["li"]] == "g"
    assert state[links[("e_in", "w_out", "0")]["li"]] == "G"
    assert state[links[("w_in", "e_out", "0")]["li"]] == "G"
    ok = set_program(net, tmp_path / "ok.net.xml", "C", [(30, state), (3, state.replace("G", "y").replace("g", "y"))])
    assert kinds(ok) <= {"never-green"}                              # one phase only, so others stay red
    both_g = state.replace("g", "G")                                 # left turn wrongly told it has priority
    bad = set_program(net, tmp_path / "bad.net.xml", "C", [(30, both_g), (3, "y" * len(both_g))])
    assert "both-priority" in kinds(bad)


def test_priority_given_to_the_wrong_one(tmp_path):
    net = cross_roads(tmp_path)
    links = links_by_road(net)
    left, ahead = links[("w_in", "n_out", "0")], links[("e_in", "w_out", "0")]
    swapped = state_with(net, {("w_in", "n_out"): "G", ("e_in", "w_out"): "g"})
    bad = set_program(net, tmp_path / "bad.net.xml", "C", [(30, swapped), (3, "y" * len(swapped))])
    found = [f for f in errors(bad) if f["kind"] == "wrong-priority"]
    assert found and set(found[0]["links"]) == {left["li"], ahead["li"]}
    out = tmp_path / "out.net.xml"
    fix_network(bad, out)
    assert Net(out).programs[0]["phases"][0]["state"][left["li"]] == "g"


def test_never_green_no_yellow_and_length(tmp_path):
    net = cross_roads(tmp_path)
    good = Net(net).programs[0]["phases"]
    n = len(good[0]["state"])
    assert not {"never-green", "no-yellow", "state-length"} & {f["kind"] for f in find_conflicts(net)}
    first = good[0]["state"]
    bad = set_program(net, tmp_path / "bad.net.xml", "C", [(30, first), (30, "r" * n)])
    found = find_conflicts(bad)
    assert {"never-green", "no-yellow"} <= {f["kind"] for f in found}
    short = set_program(net, tmp_path / "short.net.xml", "C", [(30, "G" * (n - 1))])
    assert "state-length" in kinds(short)


def test_one_light_for_two_junctions(tmp_path):
    """The light's link number and the junction's request number are then different things."""
    nodes = {"A": (0, 0, 'type="traffic_light" tl="X"'), "B": (100, 0, 'type="traffic_light" tl="X"'),
             "w": (-200, 0), "e": (300, 0), "as": (0, -200), "bs": (100, -200), "an": (0, 200), "bn": (100, 200)}
    edges = [("w_A", "w", "A", 1), ("A_B", "A", "B", 1), ("B_e", "B", "e", 1), ("as_A", "as", "A", 1),
             ("A_an", "A", "an", 1), ("bs_B", "bs", "B", 1), ("B_bn", "B", "bn", 1)]
    net = build(tmp_path, nodes, edges)
    parsed = Net(net)
    links = parsed.links_of("X")
    assert {k["junction"] for k in links} == {"A", "B"}
    assert any(k["li"] != k["request"] for k in links)
    assert errors(net) == []
    n = max(k["li"] for k in links) + 1
    bad = set_program(net, tmp_path / "bad.net.xml", "X", [(30, "G" * n), (3, "y" * n)])
    hit = {next(k["junction"] for k in links if k["li"] == li) for f in errors(bad) for li in f["links"]}
    assert hit == {"A", "B"}                                          # conflicts found at both junctions
    # a conflict is only ever reported inside one junction
    for f in errors(bad):
        assert len({k["junction"] for k in links if k["li"] in f["links"]}) == 1
