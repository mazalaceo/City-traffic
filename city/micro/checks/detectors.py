"""Report SUMO 1.29 actuated link warnings without changing a signal or running trips."""
import argparse
import re
import subprocess
import xml.etree.ElementTree as ET

import runfiles
from netfile import Net, open_text


WARNING = re.compile(r"At actuated tlLogic '(.+?)', linkIndex ([\d, ]+) has no controlling detector")


def affected(net, log):
    """One row per warned index and lane connection. Keep unresolved indices too."""
    pairs = set()
    for light, numbers in WARNING.findall(log):
        pairs.update((light, int(n)) for n in numbers.split(","))
    links = {}
    for k in net.links:
        for number in {k["li"], k["li2"]}:
            if (k["tl"], number) in pairs:
                links.setdefault((k["tl"], number), []).append((k["from_lane"], k["to_lane"]))
    return [(tl, i, frm, to) for tl, i in sorted(pairs)
            for frm, to in links.get((tl, i), [("?", "?")])]


def load_warnings(path):
    done = subprocess.run([runfiles.sumo_binary(), "-n", str(path), "--end", "0", "--no-step-log"],
                          text=True, capture_output=True, timeout=120)
    if done.returncode:
        raise runfiles.Missing(done.stderr.strip() or "SUMO could not load the network")
    return done.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("net")
    parser.add_argument("--log", help="read an existing SUMO log instead of loading the map in SUMO")
    args = parser.parse_args()
    try:
        if args.log:
            with open_text(args.log) as f:
                log = f.read()
        else:
            log = load_warnings(args.net)
        rows = affected(Net(args.net), log)
    except (OSError, ET.ParseError, runfiles.Missing, subprocess.TimeoutExpired) as error:
        parser.error(str(error))
    print("VERIFIED (SUMO warnings)  light  linkIndex  from lane -> to lane")
    for tl, index, frm, to in rows:
        print(f"  {tl}  {index}  {frm} -> {to}")
    print(f"{len({r[0] for r in rows})} lights, {len({r[:2] for r in rows})} warned indices, "
          f"{len(rows)} rows. Report only.")


if __name__ == "__main__":
    main()
