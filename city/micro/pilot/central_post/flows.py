"""Count, for each turn at this junction, how many trips of the city model's frozen scenario use it.

These are MODEL ESTIMATES (one morning hour of the scenario), not traffic counts.
Run:  python3 flows.py path/to/trips_100.rou.xml      -> writes flows.json
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pilot_flows                        # noqa: E402  (the counting, shared with other junctions)

# Edges of the CITY network that mark "arriving at the junction" and "leaving it", per arm.
# The city network has two roads per approach piece and small slip roads; these are all covered.
CITY_IN = {"W": ["1537180319"], "E": ["1537180316", "1537180317", "1537180318"],
           "N": ["1537180295"], "S": ["-430348648#1", "-1326469952"]}
CITY_OUT = {"W": ["1537180312", "1057499912"], "E": ["1057499911", "1326469951"],
            "N": ["-111314589#1"], "S": ["1326469952", "430348648#0"]}
SLIPS = {"111527413#0", "108195270"}    # mapped right-turn slip roads in the city network


if __name__ == "__main__":
    import junction as J
    pilot_flows.write(J, HERE, sys.argv[1], CITY_IN, CITY_OUT, SLIPS)
