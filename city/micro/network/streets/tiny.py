"""Build tiny made-up road maps for the tests (a few streets, built with SUMO's netconvert)."""
import os
import subprocess

SUMO_HOME = os.environ.get("SUMO_HOME", "/usr/local/lib/python3.13/site-packages/sumo")


def build(folder, nodes, edges, delete=(), turnarounds=True):
    """nodes: {id: (x, y)} or {id: (x, y, type)}; edges: [(id, from, to, name, [shape points])].
    Returns the path of the map file."""
    nod, edg, con, out = (os.path.join(folder, f) for f in ("n.nod.xml", "e.edg.xml", "c.con.xml", "t.net.xml"))
    with open(nod, "w", encoding="utf-8") as f:
        f.write("<nodes>\n")
        for i, v in nodes.items():
            kind = f' type="{v[2]}"' if len(v) > 2 else ""
            f.write(f'<node id="{i}" x="{v[0]}" y="{v[1]}"{kind}/>\n')
        f.write("</nodes>\n")
    with open(edg, "w", encoding="utf-8") as f:
        f.write("<edges>\n")
        for e in edges:
            i, a, b, name = e[:4]
            shape = f' shape="{" ".join(f"{x},{y}" for x, y in e[4])}"' if len(e) > 4 else ""
            f.write(f'<edge id="{i}" from="{a}" to="{b}" name="{name}" type="highway.primary" speed="13.9"{shape}/>\n')
        f.write("</edges>\n")
    with open(con, "w", encoding="utf-8") as f:
        f.write("<connections>\n" + "".join(f'<delete from="{a}" to="{b}"/>\n' for a, b in delete)
                + "</connections>\n")
    cmd = [SUMO_HOME + "/bin/netconvert", "-n", nod, "-e", edg, "-o", out, "--output.street-names", "true",
           "--offset.disable-normalization", "true"]
    if delete:
        cmd += ["-x", con]
    if not turnarounds:
        cmd += ["--no-turnarounds", "true"]
    subprocess.run(cmd, check=True, capture_output=True, env=dict(os.environ, SUMO_HOME=SUMO_HOME))
    return out


def two_way(edges):
    """Add the opposite direction ('-' in front of the id) for every street."""
    back = [("-" + e[0], e[2], e[1], e[3]) + ((e[4][::-1],) if len(e) > 4 else ()) for e in edges]
    return list(edges) + back
