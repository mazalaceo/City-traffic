import math

import pytest

import runfiles
from conftest import build, drive, write_routes
from gridlock import check_gridlock, find_rings


# ---------------- planted cars in a real SUMO junction with 50 m inside lanes ----------------------

def big_junction(folder):
    """Four one-way roads crossing in a 50 m box, like a small square.  Each road's lane is 20 m from the middle."""
    nodes = {"C": (0, 0, 'type="unregulated" shape="-25,-25 25,-25 25,25 -25,25"')}
    edges = []
    arms = {"e": [(-200, -10), (-25, -10), (25, -10), (200, -10)], "n": [(10, -200), (10, -25), (10, 25), (10, 200)],
            "w": [(200, 10), (25, 10), (-25, 10), (-200, 10)], "s": [(-10, 200), (-10, 25), (-10, -25), (-10, -200)]}
    for k, (a, b, c, d) in arms.items():
        nodes[f"{k}0"], nodes[f"{k}1"] = a, d
        for name, frm, to, p, q in ((f"{k}in", f"{k}0", "C", a, b), (f"{k}out", "C", f"{k}1", c, d)):
            edges.append((name, frm, to, 1, f'spreadType="center" shape="{p[0]},{p[1]} {q[0]},{q[1]}"'))
    return build(folder, nodes, edges, [(f"{k}in", f"{k}out", 0, 0) for k in arms])


def plant(run_dir, folder, stuck_at, release=None, far_back=(), end=400):
    """Put each car in the middle of the box, `stuck_at` metres along its inside lane, and hold it there.

    Cars in `far_back` instead stay at the start of their road.  At second `release` the car "e" drives away."""
    net = big_junction(folder)
    routes = write_routes(folder / "r.rou.xml", [(k, 0, [f"{k}in", f"{k}out"]) for k in "ensw"])
    lanes = {"e": ":C_3_0", "n": ":C_2_0", "w": ":C_1_0", "s": ":C_0_0"}

    def act(traci, t):
        if t == 3:
            for k in "ensw":
                traci.vehicle.setSpeedMode(k, 0)
                if k not in far_back:
                    traci.vehicle.moveTo(k, lanes[k], stuck_at)
                traci.vehicle.setSpeed(k, 0)
        if t == release:
            traci.vehicle.setSpeed("e", 8)
            for k in "nsw":
                traci.vehicle.setSpeed(k, -1)        # hand back to SUMO's driver
                traci.vehicle.setSpeedMode(k, 0)
                traci.vehicle.setSpeed(k, 8)
    drive(run_dir, net, routes, end, act)
    return net, [routes]


def test_planted_ring_with_long_inside_lanes_fails(tmp_path):
    """The next car is 16 m ahead: a detector that only looks 7.5 m ahead misses this."""
    net, routes = plant(str(tmp_path / "run"), tmp_path, 17.0)
    r = check_gridlock(str(tmp_path / "run"), net, routes)
    assert r["status"] == "FAIL", r["lines"]
    ring = r["data"]["rings"][0]
    assert ring["cars"] == 4 and ring["kind"] == "junction"


def test_unrelated_standing_car_is_not_a_ring(tmp_path):
    net, routes = plant(str(tmp_path / "run"), tmp_path, 17.0, far_back=("n",))
    r = check_gridlock(str(tmp_path / "run"), net, routes)
    assert r["status"] == "PASS", r["lines"]


def test_ring_that_clears_is_not_gridlock(tmp_path):
    net, routes = plant(str(tmp_path / "run"), tmp_path, 17.0, release=200)
    r = check_gridlock(str(tmp_path / "run"), net, routes)
    assert r["status"] == "PASS", r["lines"]


# ---------------- natural gridlock: a small one-way loop filled up with cars -----------------------

def loop(folder):
    nodes = {"a": (0, 0), "b": (60, 0), "c": (60, 60), "d": (0, 60)}
    for k, (x, y) in list(nodes.items()):
        nodes[k + "x"] = (x * 3 - 60, y * 3 - 60)          # a road out of each corner and in to it
    edges = [("ab", "a", "b", 1), ("bc", "b", "c", 1), ("cd", "c", "d", 1), ("da", "d", "a", 1)]
    edges += [(f"in{k}", k + "x", k, 1) for k in "abcd"]
    return build(folder, nodes, edges)


def loop_cars(per_side):
    ring = ["ab", "bc", "cd", "da"]
    cars = []
    for n in range(per_side):
        for i, k in enumerate("abcd"):
            path = [f"in{k}"] + [ring[(i + j) % 4] for j in range(9)]
            cars.append((f"{k}{n}", n * 2, path))
    return cars


@pytest.mark.parametrize("per_side, expected", [(60, "FAIL"), (2, "PASS")])
def test_loop(tmp_path, per_side, expected):
    net = loop(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", loop_cars(per_side))
    runfiles.simulate(str(tmp_path / "run"), net, [routes], 1, 600)
    r = check_gridlock(str(tmp_path / "run"), net, [routes])
    assert r["status"] == expected, r["lines"]


def test_teleporting_hides_rings_so_no_answer(tmp_path):
    net = loop(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", loop_cars(60))
    runfiles.simulate(str(tmp_path / "run"), net, [routes], 1, 600, teleport=60)
    r = check_gridlock(str(tmp_path / "run"), net, [routes])
    assert r["status"] != "PASS"


# ---------------- ten "paper" scenes: cars drawn by hand, no SUMO ----------------------------------

class Paper:
    """Just enough of a network: straight lanes inside one junction "J"."""
    def __init__(self):
        self.lanes, self.links, self.edges = {}, [], {}


def scene(room, length=45.0, q=2.0, unrelated=False):
    """Four cars on a square like a pinwheel; each car's way is crossed by the next car.
    room = metres from a car's nose to the next car's side."""
    a = q + room + .9
    corners = [(0, 0), (a, 0), (a, a), (0, a)]
    net, cars = Paper(), {}
    for i, ((dx, dy), angle) in enumerate(zip([(1, 0), (0, 1), (-1, 0), (0, -1)], [90, 0, 270, 180])):
        x0, y0 = corners[i]
        if unrelated and i == 1:
            y0 -= 40                                  # car 1 stands far back on its own road
        lane = f":J_{i}_0"
        net.lanes[lane] = dict(edge=f":J_{i}", length=length,
                               shape=[(x0 + (q - 10) * dx, y0 + (q - 10) * dy),
                                      (x0 + (q - 10 + length) * dx, y0 + (q - 10 + length) * dy)])
        cars[str(i)] = dict(lane=lane, pos=10.0, speed=0.0, x=x0 + q * dx, y=y0 + q * dy, angle=angle)
    return net, cars


def clears(room, at):
    def frame(t):
        net, cars = scene(room)
        if t >= at:
            cars["1"]["speed"] = 5.0
        return net, cars
    return frame


def stalled(t):
    """Car 0 waits for a stalled car just ahead of it; far along its path car 1 stands too."""
    net, cars = scene(20)
    x = cars["0"]["x"] + 6
    net.lanes[":J_9_0"] = dict(edge=":J_9", length=1.0, shape=[(x, 0), (x + 1, 0)])    # it has no way onward
    cars["stalled"] = dict(lane=":J_9_0", pos=0.0, speed=0.0, x=x, y=0, angle=90)
    return net, cars


@pytest.mark.parametrize("frame, ring", [
    (lambda t: scene(4), True), (lambda t: scene(7), True), (lambda t: scene(9), True), (lambda t: scene(20), True),
    (lambda t: scene(4, unrelated=True), False), (lambda t: scene(20, unrelated=True), False),
    (clears(4, 200), False), (clears(20, 200), False), (clears(4, 500), False), (stalled, False)],
    ids=["ring4", "ring7", "ring9", "ring20", "unrelated4", "unrelated20", "queue4", "queue20", "ring-clears", "stalled"])
def test_paper_scene(frame, ring):
    net = frame(0)[0]
    snapshots = ((t, frame(t)[1]) for t in range(0, 601, 10))
    assert bool(find_rings(net, snapshots, {})[0]) is ring


def test_without_unfinished_routes_no_answer(tmp_path):
    """The stuck cars are exactly the unfinished ones: without their roads a ring could be missed."""
    net = loop(tmp_path)
    routes = write_routes(tmp_path / "r.rou.xml", loop_cars(2))
    run = str(tmp_path / "run")
    options = runfiles.sumo_options(run, net, [routes], 1, 600)
    i = options.index("--vehroute-output.write-unfinished")
    del options[i:i + 2]
    import subprocess
    subprocess.run([runfiles.sumo_binary()] + options, check=True, capture_output=True)
    assert check_gridlock(run, net, [routes])["status"] == "INCONCLUSIVE"
