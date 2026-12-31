"""Tests of the two map edits used to split the empty-road time.  Run:  pytest test_empty_road_gap.py"""
from empty_road_gap import all_green, fast_junctions

NET = """<tlLogic id="a" type="static"><phase duration="40" state="rrGG"/></tlLogic>
<tlLogic id="b" type="static"><phase duration="40" state="ry"/></tlLogic>
<lane id=":a_0_0" index="0" speed="6.50" length="10"/>
<lane id="road_0" index="0" speed="16.67" length="100"/>"""


def test_all_lights_green():
    out = all_green(NET)
    assert 'state="GGGG"' in out and 'state="GG"' in out


def test_only_chosen_lights_green():
    out = all_green(NET, {"b"})
    assert 'state="rrGG"' in out and 'state="GG"' in out


def test_only_junction_speeds_change():
    out = fast_junctions(NET)
    assert 'speed="27.78" length="10"' in out and 'speed="16.67"' in out
