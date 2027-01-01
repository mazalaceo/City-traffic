"""Synthetic XML tests, including censored and missing observations."""
from pathlib import Path

import pytest

from measures import collect, demand, stands, teleport_windows


def fixture(tmp_path):
    routes = tmp_path / "routes.xml"
    routes.write_text('<routes><vehicle id="a" depart="0"/><vehicle id="b" depart="100"/></routes>')
    trip = tmp_path / "tripinfo.xml"
    trip.write_text('<tripinfos><tripinfo id="a" depart="0" arrival="-1" timeLoss="250" departDelay="0"/>'
                    '<tripinfo id="b" depart="-1" arrival="-1" timeLoss="-1" departDelay="-1"/></tripinfos>')
    fcd = tmp_path / "fcd.xml"
    fcd.write_text('<fcd-export>' + ''.join(f'<timestep time="{i}"><vehicle id="a" speed="0"/></timestep>'
                                           for i in range(301)) + '</fcd-export>')
    log = tmp_path / "sumo.log"
    log.write_text('Simulation ended at time: 301.000.\n')
    return routes, trip, fcd, log


def test_all_cars_and_unfinished_delay(tmp_path):
    paths = fixture(tmp_path)
    result = collect(*paths, 0, 301, 1)
    assert result["values"] == {"lifts": 0, "stand300": 1, "delay": 225.5, "not_finished": 2}
    assert result["never_entered"] == 1
    assert result["delay_upper"] == 251
    # A lifted finished car also has unknown full delay.
    paths[1].write_text(paths[1].read_text().replace('arrival="-1" timeLoss="250"',
        'arrival="300" timeLoss="250"'))
    paths[2].write_text(paths[2].read_text().replace('<timestep time="300"><vehicle id="a" speed="0"/></timestep>', '<timestep time="300"/>'))
    paths[3].write_text("Warning: Teleporting vehicle 'a'; waited too long (jam), lane='x_0', time=300.000.\nSimulation ended at time: 301.000.\n")
    assert collect(*paths, 0, 301, 1)["delay_upper"] == 251


def test_continuity_and_speed_threshold(tmp_path):
    paths = fixture(tmp_path)
    paths[2].write_text(paths[2].read_text().replace('time="150"><vehicle id="a" speed="0"',
        'time="150"><vehicle id="a" speed="0.1"'))
    assert collect(*paths, 0, 301, 1)["values"]["stand300"] == 0


def test_incomplete_inputs(tmp_path):
    paths = fixture(tmp_path)
    paths[2].write_text(paths[2].read_text().replace('<timestep time="150"><vehicle id="a" speed="0"/></timestep>', ''))
    with pytest.raises(ValueError, match="FCD step"):
        collect(*paths, 0, 301, 1)
    paths = fixture(tmp_path)
    paths[2].write_text(paths[2].read_text().replace('<vehicle id="a" speed="0"/>', '', 1))
    with pytest.raises(ValueError, match="coverage"):
        collect(*paths, 0, 301, 1)
    paths = fixture(tmp_path)
    paths[1].write_text('<tripinfos/>')
    with pytest.raises(ValueError, match="all cars"):
        collect(*paths, 0, 301, 1)
    with pytest.raises(FileNotFoundError):
        demand(tmp_path / "missing")
    paths[0].write_text('<routes/>')
    with pytest.raises(ValueError, match="empty"):
        demand(paths[0])


def test_sum_waits_is_not_continuous(tmp_path):
    # 150+150 seconds stopped, separated by movement, is not a 300-second stand.
    trip = {"a": {"depart": 0, "arrival": -1}}
    path = tmp_path / "fcd.xml"
    path.write_text('<fcd-export>' + ''.join(
        f'<timestep time="{i}"><vehicle id="a" speed="{1 if i == 150 else 0}"/></timestep>'
        for i in range(301)) + '</fcd-export>')
    assert stands(path, trip, 0, 301, 1) == set()


def test_exact_300_boundary(tmp_path):
    paths = fixture(tmp_path)
    paths[2].write_text(paths[2].read_text().replace('<timestep time="300"><vehicle id="a" speed="0"/></timestep>', ''))
    paths[3].write_text("Simulation ended at time: 300.000.\n")
    assert collect(*paths, 0, 300, 1)["values"]["stand300"] == 0


def test_teleport_gap_resets_stand_and_censors_delay(tmp_path):
    paths = fixture(tmp_path)
    paths[2].write_text(paths[2].read_text().replace('<timestep time="150"><vehicle id="a" speed="0"/></timestep>', '<timestep time="150"/>'))
    paths[3].write_text("Warning: Teleporting vehicle 'a'; waited too long (jam), lane='x_0', time=150.000.\n"
                        "Warning: Vehicle 'a' ends teleporting on edge 'y', time=151.000.\nSimulation ended at time: 301.000.\n")
    result = collect(*paths, 0, 301, 1)
    assert result["values"]["lifts"] == 1
    assert result["values"]["stand300"] == 0
    assert result["delay_upper"] == 251


def test_empty_log_refused(tmp_path):
    paths = fixture(tmp_path)
    paths[3].write_text("")
    with pytest.raises(ValueError, match="log"):
        collect(*paths, 0, 301, 1)


def test_invalid_teleport_times_refused(tmp_path):
    with pytest.raises(ValueError, match="missing teleport time"):
        teleport_windows("Teleporting vehicle 'a'; waited too long", 301)
    with pytest.raises(ValueError, match="chronology"):
        teleport_windows("Teleporting vehicle 'a'; time=150.000.\nVehicle 'a' ends teleporting; time=100.000.", 301)
    with pytest.raises(ValueError, match="outside"):
        teleport_windows("Teleporting vehicle 'a'; time=302.000.", 301)


@pytest.mark.parametrize("third_arrival,removed", [(-1, ""), (70, ' vaporized="collision"')])
def test_four_car_delay_bounds_by_hand(tmp_path, third_arrival, removed):
    paths = fixture(tmp_path)
    paths[0].write_text('<routes>' + ''.join(
        f'<vehicle id="{car}" depart="0"/>' for car in 'abcd'
    ) + '</routes>')
    # Normal 10; lifted finished 20; unfinished 30; never entered 100.
    rows = [('a', 0, 50, 10), ('b', 0, 60, 20),
            ('c', 0, third_arrival, 30), ('d', -1, -1, -1)]
    paths[1].write_text('<tripinfos>' + ''.join(
        f'<tripinfo id="{car}" depart="{dep}" arrival="{arr}" '
        f'timeLoss="{loss}" departDelay="0"{removed if car == "c" else ""}/>'
        for car, dep, arr, loss in rows
    ) + '</tripinfos>')
    paths[2].write_text('<fcd-export>' + ''.join(
        f'<timestep time="{t}">' + ''.join(
            f'<vehicle id="{car}" speed="1"/>'
            for car, dep, arr, loss in rows
            if dep >= 0 and (arr < 0 or t < arr)
        ) + '</timestep>' for t in range(100)
    ) + '</fcd-export>')
    paths[3].write_text(
        "Teleporting vehicle 'b'; time=60.000.\n"
        "Vehicle 'b' teleports beyond arrival edge 'x'; time=60.000.\n"
        "Simulation ended at time: 100.000.\n"
    )
    result = collect(*paths, 0, 100, 1)
    assert result['delay_lower'] == 40
    assert result['delay_upper'] == 77.5
