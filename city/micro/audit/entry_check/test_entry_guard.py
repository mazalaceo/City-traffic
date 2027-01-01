"""ASSUMED small files, including a scaled version of the published fault."""

import gzip
import xml.etree.ElementTree as ET

import pytest

from entry_guard import entry_guard


def files(tmp_path, cars, trips, named=False, end=None):
    routes = ET.Element("routes")
    if named:
        ET.SubElement(routes, "route", id="named", edges="entry exit")
    for name, depart in cars:
        car = ET.SubElement(routes, "vehicle", id=name, depart=str(depart))
        if named:
            car.set("route", "named")
        else:
            ET.SubElement(car, "route", edges="entry exit")
    path = tmp_path / "routes.xml"
    ET.ElementTree(routes).write(path)
    records = ET.Element("tripinfos")
    for name, depart, wait, loss in trips:
        ET.SubElement(records, "tripinfo", id=name, depart=str(depart), departDelay=str(wait), timeLoss=str(loss))
    text = ET.tostring(records)
    if end is not None:
        text = f'<!-- <sumoConfiguration><time><end value="{end}"/></time></sumoConfiguration> -->'.encode() + text
    trip = tmp_path / "tripinfo.xml"
    trip.write_bytes(text)
    return trip, path


def test_scaled_known_fault_and_good_case(tmp_path):
    trip, route = files(tmp_path, [(str(i), 0) for i in range(3)],
                        [(str(i), 1122, 1122, 54.2) for i in range(3)])
    bad = entry_guard(trip, route)["entry"]
    assert bad["mean_wait_s"] == 1122
    assert bad["road_mean_per_entered_s"] == pytest.approx(54.2)
    assert bad["warning"] == "ENTRANCE TOO SHORT OR TOO FULL"
    trip, route = files(tmp_path, [(str(i), 0) for i in range(3)],
                        [(str(i), 20, 20, 54.2) for i in range(3)])
    good = entry_guard(trip, route)["entry"]
    assert good["mean_wait_s"] == 20
    assert good["warning"] is None
    assert good["delay_on_road_s"] == bad["delay_on_road_s"]


def test_never_entered_and_future_are_not_driving(tmp_path):
    trip, route = files(tmp_path, [("a", 1), ("b", 10), ("future", 601)],
                        [("a", 300, 299, 8), ("b", -1, -1, -1), ("future", -1, -1, -1)], end=600)
    row = entry_guard(trip, route)["entry"]
    assert (row["scheduled"], row["entered"], row["never_entered"]) == (2, 1, 1)
    assert row["waiting_to_enter_s"] == 889
    assert row["delay_on_road_s"] == 8
    assert row["entries_5min"] == {1: 1}
    assert row["waiting_is_lower_bound"]


def test_named_routes_gzip_and_window_boundaries(tmp_path):
    trip, route = files(tmp_path, [("a", 0), ("b", 0), ("c", 0)],
                        [("a", 299.5, 299.5, 1), ("b", 300, 300, 2), ("c", 600, 600, 3)], named=True)
    packed = tmp_path / "trips.xml.gz"
    packed.write_bytes(gzip.compress(trip.read_bytes()))
    assert entry_guard(packed, route, end_s=601)["entry"]["entries_5min"] == {0: 1, 1: 1, 2: 1}


def test_separate_entrances_and_strict_limit(tmp_path):
    trip, route = files(tmp_path, [("a", 0), ("b", 0)], [("a", 60, 60, 1), ("b", 61, 61, 2)])
    tree = ET.parse(route)
    tree.getroot()[1].find("route").set("edges", "other exit")
    tree.write(route)
    data = entry_guard(trip, route)
    assert data["entry"]["warning"] is None
    assert data["other"]["warning"]


@pytest.mark.parametrize("records", [[], [("unknown", 0, 0, 0)], [("a", 0, 0, 0)] * 2,
                                    [("a", 0, -1, 0)], [("a", 0, 0, -1)], [("a", 0, 0, float("nan"))]])
def test_bad_records_are_refused(tmp_path, records):
    trip, route = files(tmp_path, [("a", 0)], records)
    with pytest.raises(ValueError):
        entry_guard(trip, route)


def test_missing_horizon_is_explicit(tmp_path):
    trip, route = files(tmp_path, [("a", 10)], [("a", -1, -1, -1)])
    with pytest.raises(ValueError, match="end_s"):
        entry_guard(trip, route)
    assert entry_guard(trip, route, end_s=100)["entry"]["waiting_to_enter_s"] == 90


@pytest.mark.parametrize("change", ["duplicate", "flow", "distribution", "reference", "ambiguous"])
def test_bad_schedules_are_refused(tmp_path, change):
    trip, route = files(tmp_path, [("a", 0)], [("a", 0, 0, 0)])
    tree = ET.parse(route)
    root = tree.getroot()
    if change == "duplicate":
        root.append(ET.fromstring(ET.tostring(root[0])))
    elif change in ("flow", "distribution"):
        ET.SubElement(root, "flow" if change == "flow" else "routeDistribution")
    elif change == "reference":
        root[0].remove(root[0][0])
        root[0].set("route", "absent")
    else:
        root[0].set("route", "named")
    tree.write(route)
    with pytest.raises(ValueError):
        entry_guard(trip, route)


def test_all_outside_has_unknown_road_mean(tmp_path):
    trip, route = files(tmp_path, [("a", 0)], [("a", -1, 99, -1)])
    row = entry_guard(trip, route)["entry"]
    assert row["road_mean_per_entered_s"] is None
    assert row["never_entered"] == 1


@pytest.mark.parametrize("limit", [-1, float("nan"), float("inf")])
def test_invalid_limit(tmp_path, limit):
    trip, route = files(tmp_path, [("a", 0)], [("a", 0, 0, 0)])
    with pytest.raises(ValueError):
        entry_guard(trip, route, limit_s=limit)
