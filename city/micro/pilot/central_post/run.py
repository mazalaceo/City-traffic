"""Run the Central Post junction: 07:45 warm-up, then measure 08:00-09:00.

    python3 run.py                       # seeds 42 43 44, results in build/
    python3 run.py --out DIR --ubtrace FILE      # also write the viewer recording (first seed)
    python3 run.py --smooth-lane-changes         # lane changes slide over 3 s (cars then overlap)
    python3 run.py --bus-share 0.05      # ASSUMED: 5% of Peace Avenue through cars are buses
    python3 run.py --all-red 2            # variant: 2 s all red (base is 0)
    python3 run.py --driver-set textbook # ASSUMED slower drivers: about 2 s per queued car
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import junction as J                      # noqa: E402
import pilot_run                          # noqa: E402  (the work is shared with other junctions)

T_FROM = pilot_run.T_FROM


def run_seed(seed, out, net, light, flows, bus_share=0.0, end=pilot_run.T_TO, t_from=T_FROM, **more):
    """One simulation of this junction. See pilot_run.run_seed."""
    return pilot_run.run_seed(J, seed, out, net, light, flows, bus_share, end, t_from, **more)


if __name__ == "__main__":
    pilot_run.main(J, HERE, title="Төв шуудангийн уулзвар, 08:00-08:15",
                   scenario="MODEL ESTIMATE flows, 2022 signal plan, not validated", description=__doc__)
