"""Run the Ikh Mongol junction: 07:45 warm-up, then measure 08:00-09:00.

    python3 run_ikh.py                       # seeds 42 43 44, results in build/
    python3 run_ikh.py --out DIR --ubtrace FILE      # also write the viewer recording (first seed)
    python3 run_ikh.py --all-red 2            # variant: 2 s all red (base is 0)
    python3 run_ikh.py --driver-set textbook # ASSUMED slower drivers: about 2 s per queued car
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ikh_junction as J                  # noqa: E402
import pilot_run                          # noqa: E402  (the work is shared with other junctions)

if __name__ == "__main__":
    pilot_run.main(J, HERE, title="Их Монгол уулзвар, 08:00-08:15",
                   scenario="MODEL ESTIMATE flows, 2022 signal plan, not validated", description=__doc__)
