"""patch.py on the small hand-made map of test_split.py.  Run: python3 -m pytest -q test_patch.py"""
import re

import pytest

import drawings
import patch
from test_split import DIVIDED, build, listed

# road "4" is the turn-back link at the far end: no crossing junction is on it
FAR = "4_0"


def made(folder):
    net = build(folder, DIVIDED)
    rows = [{k: str(v) for k, v in r.items()} for r in listed(folder, net)[0]]
    return net, rows


def spoil(path, lane, name, value, out):
    """A copy of a map with one attribute of one lane changed."""
    text = path.read_text()
    new = re.sub(rf'(<lane id="{re.escape(lane)}" [^>]*? {name}=")[^"]*', rf"\g<1>{value}", text, count=1)
    assert new != text
    out.write_text(new)
    return out


@pytest.mark.parametrize("kind", ["joined", "closed"])
def test_the_patch_changes_only_the_crossing_and_loads(tmp_path, kind):
    net, rows = made(tmp_path)
    drawing = tmp_path / "drawing.net.xml"
    drawings.draw(net, drawing, rows, kind)
    # a change far away in the drawing must not reach the patched map
    drawing = spoil(drawing, FAR, "speed", "1.00", tmp_path / "spoilt.net.xml")
    out = tmp_path / "patched.net.xml"
    city = patch.Map(net)
    patch.patch(city, patch.Map(drawing), rows, out)
    changed, wrong = patch.check(net, out, rows)
    assert wrong == [] and changed["piece of road", "removed"] == 2
    new = patch.Map(out)
    assert new.head == city.head and new.text["edge", "4"] == city.text["edge", "4"]
    assert not drawings.pieces_of(rows) & set(new.roads)
    # SUMO loads it with nothing new to say
    (tmp_path / "cars.xml").write_text('<routes><vehicle id="a" depart="0"><route edges="3#0 3#1 3#2"/></vehicle>'
                                       "</routes>")
    drawings.new_cars(tmp_path / "cars.xml", out, rows, kind, tmp_path / "moved.xml")
    before = patch.run_sumo(net, tmp_path / "cars.xml", tmp_path)[0]
    after, set_off = patch.run_sumo(out, tmp_path / "moved.xml", tmp_path)
    assert set_off == 1 and not after - before


def test_a_change_elsewhere_is_caught(tmp_path):
    net, rows = made(tmp_path)
    drawing = tmp_path / "drawing.net.xml"
    drawings.draw(net, drawing, rows, "joined")
    out = tmp_path / "patched.net.xml"
    patch.patch(patch.Map(net), patch.Map(drawing), rows, out)
    for lane, name, value in ((FAR, "speed", "1.00"),                    # a road away from the crossing
                              ("1#0_0", "speed", "1.00"),                # a road touching it, not its shape
                              ("1#0_0", "shape", "0.00,0.00 9.00,9.00")):      # the far end of that road
        spoilt = spoil(out, lane, name, value, tmp_path / "bad.net.xml")
        assert patch.check(net, spoilt, rows)[1], (lane, name)
    text = out.read_text()
    (tmp_path / "bad.net.xml").write_text(text.replace("</net>", '    <tlLogic id="x" programID="0"/>\n</net>'))
    assert patch.check(net, tmp_path / "bad.net.xml", rows)[1]


def test_a_pair_in_a_roundabout_record_is_left_out(tmp_path):
    net, rows = made(tmp_path)
    assert patch.patchable(patch.Map(net), rows) == (rows, [])
    net.write_text(net.read_text().replace("</net>", '    <roundabout nodes="10002 9" edges="9"/>\n</net>'))
    assert patch.patchable(patch.Map(net), rows) == ([], rows)


def test_moving_the_end_of_a_lane():
    old = ["0.00,0.00", "5.00,0.00", "10.00,0.00"]
    assert patch.move_end(old, ["0.00,0.00", "7.00,0.00"])[0] == ["0.00,0.00", "5.00,0.00", "7.00,0.00"]   # cut
    assert patch.move_end(old, ["0.00,0.00", "12.00,0.00"])[0] == ["0.00,0.00", "5.00,0.00", "12.00,0.00"]  # longer
    assert patch.move_end(old, ["-0.20,0.00", "0.00,0.00"])[0] == ["0.00,0.00", "0.20,0.00"]        # only a stub
    with pytest.raises(ValueError, match="cannot be cut"):
        patch.move_end(old, ["-9.00,0.00", "-1.00,0.00"])


def test_verdict_says_when_it_cannot_tell():
    import matched
    assert matched.verdict([(1, 10)] * 15, 0.2)[3] == "MET"
    assert matched.verdict([(30, 10)] * 15, 1.25)[3] == "BROKEN"
    assert matched.verdict([(10, 10)] * 14 + [(400, 10)], 1.25)[3] == "CANNOT TELL"      # one very bad morning
