"""Make the SUMO network and the light programs from the hand-written XML files.

Run:  python3 build.py [output folder]      (default: ./build)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import junction as J                      # noqa: E402
import pilot_build                        # noqa: E402  (the work is shared with other junctions)


put_program_in_net = pilot_build.put_program_in_net     # swaps the light program inside a net


def signal_links(net):
    """List the light's links: number, from-arm, to-arm and the lane connection."""
    return pilot_build.signal_links(J, net)


def build(out=None, plan="06-10"):
    return pilot_build.build(J, HERE, out or os.path.join(HERE, "build"), plan)


if __name__ == "__main__":
    net, lights = build(sys.argv[1] if len(sys.argv) > 1 else None)
    print("wrote", net)
    for f in lights.values():
        print("wrote", f)
