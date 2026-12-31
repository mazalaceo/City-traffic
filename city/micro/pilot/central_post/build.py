"""Make the SUMO network and the light programs from the hand-written XML files.

Run:  python3 build.py [output folder]      (default: ./build)
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import junction as J                      # noqa: E402
import pilot_sim                          # noqa: E402
sumolib = pilot_sim.sumolib


def build_net(out):
    """Run netconvert (SUMO's network builder) on the three hand-written files."""
    net = os.path.join(out, "junction.net.xml")
    subprocess.run([pilot_sim.tool("netconvert"),
                    "--node-files", os.path.join(HERE, "nodes.nod.xml"),
                    "--edge-files", os.path.join(HERE, "edges.edg.xml"),
                    "--connection-files", os.path.join(HERE, "connections.con.xml"),
                    "--offset.disable-normalization", "true",   # keep our metres
                    "--no-turnarounds", "true",                 # no U-turns
                    "--junctions.internal-link-detail", "20",   # smooth turning paths
                    "-o", net], check=True, capture_output=True)
    return net


def signal_links(net):
    """List the light's links: number, from-arm, to-arm and the lane connection."""
    n = sumolib.net.readNet(net, withInternal=True)
    node = n.getNode("J")
    arm_of = {e: a for a, es in J.ARM_EDGES.items() for e in es}
    exit_of = {e: a for a, e in J.EXIT_EDGE.items()}
    links = []
    for i, conns in n.getTLS("J").getLinks().items():
        for lane_in, lane_out, _ in conns:
            conn = [c for c in lane_in.getEdge().getOutgoing()[lane_out.getEdge()]
                    if c.getFromLane() == lane_in and c.getToLane() == lane_out][0]
            links.append(dict(i=i, move=arm_of[lane_in.getEdge().getID()] + "-" +
                              exit_of[lane_out.getEdge().getID()],
                              frm=lane_in.getID(), to=lane_out.getID(), conn=conn,
                              dir=conn.getDirection()))
    return node, sorted(links, key=lambda x: x["i"])


def light_states(node, links, phase):
    """The colour string of every link for one phase: green, yellow and all-red part."""
    now = set(J.PHASES[phase])
    after = set(J.PHASES[(phase + 1) % 4])          # movements that stay green do not turn yellow

    def state(on, rest):
        chars = []
        for a in links:
            if a["move"] not in on:
                chars.append(rest.get(a["move"], "r"))
                continue
            # 'g' = green but must give way: only if a green crossing path has right of way
            give_way = any(b["i"] != a["i"] and b["move"] in on
                           and node.areFoes(node.getLinkIndex(a["conn"]), node.getLinkIndex(b["conn"]))
                           and node.forbids(b["conn"], a["conn"])
                           for b in links)
            chars.append("g" if give_way else "G")
        return "".join(chars)

    ending = {m: "y" for m in now - after}
    return state(now, {}), state(now & after, ending), state(now & after, {})


def write_lights(net, out):
    """One file per day plan. Each phase = green, then 3 s yellow, then 2 s all red."""
    node, links = signal_links(net)
    files = {}
    for plan, lengths in J.PLANS.items():
        rows = []
        for k, seconds in enumerate(lengths):
            green, yellow, red = light_states(node, links, k)
            rows += [(seconds - J.YELLOW - J.ALL_RED, green, "P%d" % (k + 1)),
                     (J.YELLOW, yellow, "P%d yellow" % (k + 1)),
                     (J.ALL_RED, red, "P%d all red" % (k + 1))]
        path = os.path.join(out, "lights_%s.add.xml" % plan)
        with open(path, "w") as f:
            f.write("<additional>\n  <!-- VERIFIED phase lengths; yellow and all red ASSUMED -->\n")
            f.write('  <tlLogic id="J" type="static" programID="plan%s" offset="%d">\n'
                    % (plan, J.LIGHT_OFFSET))
            for d, s, name in rows:
                f.write('    <phase duration="%d" state="%s" name="%s"/>\n' % (d, s, name))
            f.write("  </tlLogic>\n</additional>\n")
        files[plan] = path
    return files


def put_program_in_net(net, lights_file):
    """Replace netconvert's automatic light program inside the net by ours, so that whoever
    opens or checks the net sees the program that really runs."""
    with open(lights_file) as f:
        ours = re.search(r"<tlLogic.*?</tlLogic>", f.read(), re.S).group(0)
    with open(net, encoding="utf-8") as f:
        text = f.read()
    text, n = re.subn(r"<tlLogic.*?</tlLogic>", lambda m: ours, text, flags=re.S)
    assert n == 1, "expected exactly one light program in the net"
    with open(net, "w", encoding="utf-8") as f:
        f.write(text)


def build(out=None, plan="06-10"):
    out = out or os.path.join(HERE, "build")
    os.makedirs(out, exist_ok=True)
    net = build_net(out)
    lights = write_lights(net, out)
    put_program_in_net(net, lights[plan])
    return net, lights


if __name__ == "__main__":
    net, lights = build(sys.argv[1] if len(sys.argv) > 1 else None)
    print("wrote", net)
    for f in lights.values():
        print("wrote", f)
