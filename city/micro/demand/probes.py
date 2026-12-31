"""Repeat the original routing diagnostics. No simulation or published loads."""
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from routing import Router, loads
from streets import Network


def graph(net_file):
    net = Network(net_file)
    core = np.flatnonzero(net.core).astype(np.int32)
    eligible = net.candidates()[0]
    router = Router(net.turns)
    for vertices, seed, batches, size in [(core, 22, 1, 20000), (eligible, 2, 3, 25000)]:
        rng = np.random.default_rng(seed)
        for _ in range(batches):
            a, b = rng.choice(vertices, size), rng.choice(vertices, size)
            # A graph query needs two distinct vertices.
            b[a == b] = vertices[0]
            b[a == b] = vertices[1]
            record = {}
            loads(router, net.nodes, a, b, record)
            print(record)
    router.close()


def verify_routes(trips, routes):
    expected = {t.get("id"): (t.get("from"), t.get("to")) for t in ET.parse(trips).iter("trip")}
    if len(expected) != 25000:
        raise ValueError("unexpected probe size")
    for car in ET.parse(routes).iter("vehicle"):
        path = car.find("route").get("edges").split()
        if expected.pop(car.get("id")) != (path[0], path[-1]):
            raise ValueError("different route endpoints")
    if expected:
        raise ValueError("incomplete routes")
    print("25000 routes matched by ID and both streets")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--net", type=Path)
    group.add_argument("--routed", nargs=2, type=Path, metavar=("TRIPS", "ROUTES"))
    args = parser.parse_args()
    if args.net:
        graph(args.net)
    else:
        verify_routes(*args.routed)
