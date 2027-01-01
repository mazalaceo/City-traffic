"""ASSUMED tiny SOFTWARE TESTS. No city files needed."""
from xml.etree import ElementTree as ET

import pytest

from cuts import edges, restore
from lifts import distinct, episodes, events
from local import long_stops
from routes import bridges, translate


def test_first_wait_from_unsorted_log_and_repeats():
    rows = events("""
Warning: Teleporting vehicle 'b'; waited too long (jam), lane='a_0', time=709.00.
Warning: Teleporting vehicle 'a'; waited too long (yield), lane='a_1', time=403.00.
Warning: Teleporting vehicle 'b'; waited too long (wrong lane), lane='a_0', time=1014.00.
""")
    jam, = episodes([dict(r, place="centre") for r in rows])
    assert (jam[0]["car"], jam[0]["reason"]) == ("a", "yield")
    assert len(jam) == 3 and distinct(jam) == 2


def test_two_places_or_times():
    groups = episodes([dict(place=p, second=t, car=str(t)) for p, t in
                       [("west", 500), ("east", 503), ("west", 840)]])
    assert len(list(groups)) == 3


def test_broken_route_never_skips_an_anchor():
    links = {("a", "x"), ("x", "b")}
    names = {"a": ["a"], "b": ["b"]}
    for distance, answer in [(60, ["a", "x", "b"]), (61, None)]:
        bridge = bridges(links, {"x": distance}, names)
        path, _, _ = translate(["a", "b"], ["a", "b"], names, links, bridge)
        assert path == answer
    assert translate(["a", "absent"], ["a"], names, links, bridge)[0] is None


def test_one_split_only():
    net = ET.fromstring("""<net>
    <edge id="a" from="west" to="added">
      <lane id="a_0" index="0" length="20" speed="10" shape="0,0 20,0"/>
    </edge>
    <edge id=":added_0"><lane id=":added_0_0" length="5" speed="10" shape="20,0 25,0"/></edge>
    <edge id="a~1" from="added" to="east">
      <lane id="a~1_0" index="0" length="15" speed="10" shape="25,0 40,0"/>
    </edge>
    <edge id="b" from="east" to="end"><lane id="b_0" speed="8"/></edge>
    <junction id="added"/><junction id="east" incLanes="a~1_0"><request response="0"/></junction>
    <connection from="a" to="a~1" fromLane="0" toLane="0" via=":added_0_0"/>
    <connection from="a~1" to="b" fromLane="0" toLane="0" via=":east_0_0" state="m"/>
    </net>""")
    old = ET.fromstring('<net><edge id="a" from="west" to="east"><lane speed="10"/></edge></net>')
    original = ET.tostring(net)
    out, drop = restore(net, "added", edges(old), "a")
    assert ET.tostring(net) == original
    assert drop == {"a~1"} and set(edges(out)) == {"a", "b"}
    assert edges(out)["a"].get("to") == "east"
    assert edges(out)["a"][0].get("length") == "40.00"
    assert ET.tostring(edges(out)["b"]) == ET.tostring(edges(net)["b"])
    assert out.find("junction").get("incLanes") == "a_0"
    assert out.find("junction/request").attrib == {"response": "0"}
    link, = out.findall("connection")
    assert link.attrib == {**net.findall("connection")[-1].attrib, "from": "a"}
    edges(old)["a"][0].set("speed", "9")
    with pytest.raises(AssertionError):
        restore(net, "added", edges(old), "a")


def test_stop_clock_resets_on_movement():
    frames = [(t, {"front": dict(speed=0, lane="a~1_0"),
                   "moving": dict(speed=.1 if t == 100 else 0, lane="a_0")})
              for t in range(301)]
    stopped, here = long_stops(frames, {}, "a")
    assert here == stopped == {"front": (0, "a~1_0")}


def test_stand_ends_when_the_car_moves_and_knows_the_first():
    from stands import stands
    pictures = [(t, [("first", "a_0", 90, 0), ("second", "a_0", 80 if t < 20 else 82, 0)]) for t in range(0, 40, 5)]
    pictures.append((40, []))
    found = stands(pictures)
    assert ("a", 40, True) in found                     # the first car stood all the time
    assert ("a", 20, False) in found and len(found) == 3    # the second moved 2 m at second 20: two stands


def test_a_trip_that_ends_on_a_ramp_piece_keeps_its_road():
    import routes
    names = {"a": ["a"], "b": ["b", "b~1"]}
    routes.ramps(names, ["a", "b", "b-AddedOffRampEdge", "gone"])
    assert names["b-AddedOffRampEdge"] == ["b~1"] and "gone" not in names
    links = {("a", "b"), ("b", "b~1")}
    path, why, _ = routes.translate(["a", "b", "b-AddedOffRampEdge"], ["a", "b~1"], names, links, None)
    assert (path, why) == (["a", "b", "b~1"], "exact")
