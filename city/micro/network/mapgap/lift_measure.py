"""Does the number of lifted cars depend on how often a road is cut, with the same queue? A made-up road, SOFTWARE TEST.

python3 lift_measure.py
400 m, one lane, a light at the end that lets about one car through per cycle. Same cars every time. The road is
cut 0, 1, 4 or 9 times, either by plain joints or by small side streets that nobody uses.
SUMO keeps junctions with crossing paths clear: a car waits before one until there is room behind it.
ASSUMED: all lengths, times and the light.
"""
import re
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

LENGTH, CARS, END, STANDING = 400, 40, 3600, 0.1


def build(d, cuts, streets):
    n = cuts + 1
    nodes = "".join(f'<node id="n{i}" x="{LENGTH * i / n}" y="0" type="priority"/>' for i in range(n))
    nodes += f'<node id="n{n}" x="{LENGTH}" y="0" type="traffic_light"/><node id="z" x="600" y="0"/>'
    nodes += f'<node id="up" x="{LENGTH}" y="80"/><node id="down" x="{LENGTH}" y="-80"/>'
    edges = "".join(f'<edge id="e{i}" from="n{i}" to="n{i + 1}" numLanes="1" speed="16.67" priority="12"/>' for i in range(n))
    edges += f'<edge id="end" from="n{n}" to="z" numLanes="1" speed="16.67"/>'
    edges += f'<edge id="a" from="up" to="n{n}" numLanes="1"/><edge id="b" from="n{n}" to="down" numLanes="1"/>'
    for i in range(1, n) if streets else ():
        nodes += f'<node id="u{i}" x="{LENGTH * i / n}" y="40"/><node id="v{i}" x="{LENGTH * i / n}" y="-40"/>'
        for a, b in ((f"u{i}", f"n{i}"), (f"n{i}", f"v{i}")):
            edges += f'<edge id="{a}{b}" from="{a}" to="{b}" numLanes="1" speed="4.17" priority="3"/>'
    (d / "n.xml").write_text(f"<nodes>{nodes}</nodes>")
    (d / "e.xml").write_text(f"<edges>{edges}</edges>")
    subprocess.run(["netconvert", "-n", d / "n.xml", "-e", d / "e.xml", "-o", d / "net.xml", "--no-turnarounds", "true"],
                   check=True, capture_output=True)
    return " ".join(f"e{i}" for i in range(n)) + " end"


def run(cuts, streets, cycle, green=4):
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        path = build(d, cuts, streets)
        light = ET.parse(d / "net.xml").getroot().find("tlLogic")
        state = light[0].get("state")
        index = next(int(c.get("linkIndex")) for c in ET.parse(d / "net.xml").getroot().findall("connection")
                     if c.get("tl") and c.get("from").startswith("e") and c.get("to") == "end")
        go = "".join("G" if i == index else "r" for i in range(len(state)))
        (d / "add.xml").write_text(f'<additional><tlLogic id="{light.get("id")}" type="static" programID="slow" offset="0">'
                                   f'<phase duration="{green}" state="{go}"/><phase duration="{cycle - green}" '
                                   f'state="{"r" * len(state)}"/></tlLogic></additional>')
        (d / "r.xml").write_text("<routes>" + "".join(
            f'<vehicle id="c{i}" depart="{3 * i}"><route edges="{path}"/></vehicle>' for i in range(CARS)) + "</routes>")
        out = subprocess.run(["sumo", "-n", d / "net.xml", "-r", d / "r.xml", "-a", d / "add.xml", "-e", str(END),
                              "--time-to-teleport", "300", "--no-step-log", "--duration-log.statistics", "--seed", "42", "--fcd-output", d / "f.xml",
                              "--statistic-output", d / "s.xml"], check=True, capture_output=True, text=True)
        lifted = set(re.findall(r"Teleporting vehicle '(\w+)'", out.stderr + out.stdout))
        standing = sum(float(v.get("speed")) < STANDING for v in ET.parse(d / "f.xml").getroot().iter("vehicle"))
        done = ET.parse(d / "s.xml").getroot().find("vehicleTripStatistics").get("count")
    return len(lifted), int(done), round(standing / 60)


if __name__ == "__main__":
    print("cycle  cuts  kind          lifted  finished  minutes stood by all cars")
    for cycle in (120, 200):
        for cuts in (0, 1, 4, 9):
            for streets in (False, True) if cuts else (False,):
                print(f"{cycle:5}  {cuts:4}  {'side streets' if streets else 'plain joints':12}", *run(cuts, streets, cycle))
