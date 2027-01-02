"""Small checks of the rules and of the saved tables. No simulation, no data outside the project."""
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HERE, PLACE, lifts_at, pick, window  # noqa: E402
from look import stops, tail_inside  # noqa: E402


def row(name, lifts, first=100.0):
    family, day = name.split("/")
    return dict(id=name, family=family, day=int(day[-2:]), lifts=lifts, first_time=first if lifts else "")


def test_place_uses_the_junction_a_lane_ends_at():
    edges = {"road": {"from": "x", "to": PLACE[1]}, "away": {"from": PLACE[1], "to": "x"}}
    lifts = [dict(lane="road_0"), dict(lane="away_0"), dict(lane=f":{PLACE[0]}_5_2")]
    assert lifts_at(lifts, edges) == [lifts[0], lifts[2]]


def test_pick_takes_most_lifts_and_a_partner_of_the_same_day():
    rows = [row("N/day_016", 2), row("N/day_017", 9), row("N/other_017", 0), row("N/day_018", 7)]
    rows += [row("N/other_016", 0)]
    bad, good = pick(rows)
    assert [b["id"] for b in bad] == ["N/day_017", "N/day_018", "N/day_016"]  # under 5 only fills up
    assert good[0]["id"] == "N/other_017" and good[0]["paired"] == "N/day_017"
    assert len(good) == 2  # no good morning is used twice


def test_window_stays_inside_the_morning():
    assert window(2916.0) == (2316, 3216)
    assert window(400) == (0, 700)


def test_stops_joins_one_unbroken_wait():
    frames = [dict(time=t, cars={"a": dict(wait=t - 10, lane="r_0")}) for t in (15, 40, 120)]
    assert stops(frames, 20, lambda lane: True) == [dict(vehicle="a", onset=10, lane="r_0", seconds=110)]


def test_tail_only_when_standing_on_a_short_road():
    routes = {"a": {"length": 5}}
    assert tail_inside(dict(lane="-1326469952_1", speed=0, pos=0.3), routes, "a")
    assert not tail_inside(dict(lane="-1326469952_1", speed=3, pos=0.3), routes, "a")
    assert not tail_inside(dict(lane="430348648#0_1", speed=0, pos=0.3), routes, "a")


def test_saved_tables_agree_with_the_text():
    mornings = list(csv.DictReader((HERE / "evidence/mornings.csv").open()))
    assert len(mornings) == 60
    assert sum(int(m["lifts"]) for m in mornings) == len(list(csv.DictReader((HERE / "evidence/lifts.csv").open()))) == 112
    replays = json.loads((HERE / "evidence/replays.json").read_text())
    assert len(replays) == 6 and all(r["passed"] and r["lifts_repeated"] == r["lifts_checked"] > 0 for r in replays)
    for w in json.loads((HERE / "evidence/windows.json").read_text()):
        assert (w["long_stops"] > 0) == (w["role"] == "bad")
