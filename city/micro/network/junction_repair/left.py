"""Repeat variants/place.json on the finished drawing with the split approach."""
import json
import sys
from pathlib import Path

import cuts
import engine
import journeys
from shared import read, write, require


def experiment(data, work):
    out = work / "left"
    out.mkdir()
    source = work / "1/trial/net.xml"
    center = cuts.PLACES[1][0]
    south = "cluster_13276245896_13276245897_14131069069_5541811327"
    nodes = {center, south, "12137531532", "6371949390", "6371950630", "13276245899",
             "8701687087", "10000000051932", "10000000051940", "1424255659", "6371956797"}
    net = cuts.cuts(source, {1: nodes})[1]
    base = out / "cut.xml"
    write(net, base)
    routes = data / "v25p/routes.rou.xml"
    cars = cuts.schedule(routes, {1: net}, delay=True)[1]
    write(cars, out / "visits.xml")
    cases = json.loads((cuts.HERE.parents[1] / "variants/place.json").read_text())
    for case in cases:
        require(case["turn"] == ["494966350", "-49167393#2"], "changed experiment")
        case["turn"][0] = "494966350~1"
    end = max(5400, 1 + max(int(float(v.get("depart"))) for v in cars))
    print(len(cars), "visits", end, "seconds")
    engine.experiment(base, out / "visits.xml", center, cases, out / "study", end)
    before = {v.get("id"): journeys.path(v) for v in cars}
    after = read(out / "study/prohibited/cars.xml")
    changed = [journeys.path(v) for v in after if journeys.path(v) != before[v.get("id")]]
    print("detours", len(changed), "via west", sum("1000000014170" in r for r in changed),
          "via south", sum("108195331#0~3" in r for r in changed))


if __name__ == "__main__":
    experiment(*map(Path, sys.argv[1:]))
