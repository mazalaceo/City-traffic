"""Place 9. Test a later safe stop on the long split left turn."""
import sys
from pathlib import Path

import waiting
from cuts import PLACES, read, write, require
from drawing import align, draw, shape
from alternatives import safe


def prepare(work):
    src = work / "9/base/net.xml"
    d = work / "9/curve"
    d.mkdir()
    net = waiting.read(src)
    node = PLACES[9][0]
    links = waiting.connections_at(node, net)
    i = next(i for i,c in enumerate(links) if c.get("from") == "1543045414" and c.get("dir") == "l")
    c = links[i]
    a, b = waiting.chain(c.get("via"), net[2])
    paths = [waiting.path_of(links[j], net) for j in waiting.yields_to(node, net)[i]]
    line = net[0][a] + net[0][b][1:]
    at = waiting.length(net[0][a])
    old = at
    net[0][a] = line
    while at + .25 < waiting.length(line):
        if min(waiting.distance(p, path) for p in waiting.body(c, at+.25, net)
               for path in paths) < waiting.CLEAR:
            break
        at += .25
    require(at > old, "no forward clearance")
    root = read(src)
    first, second = [root.find(f".//lane[@id='{lane}']") for lane in (a,b)]
    point = waiting.point_at(line, at)
    split = next(k for k in range(1,len(line)) if waiting.length(line[:k+1]) >= at)
    delta = (at-old) * float(second.get("length")) / waiting.length(shape(second))
    draw(first, line[:split] + [point])
    draw(second, [point] + line[split:])
    first.set("length", "%.2f" % (float(first.get("length")) + delta))
    second.set("length", "%.2f" % (float(second.get("length")) - delta))
    align(root)
    write(root, d / "net.xml")
    safe(d / "net.xml")
    (d / "cars.xml").hardlink_to(src.parent / "cars.xml")
    print("9 wait", round(old, 2), "to", round(at, 2))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
