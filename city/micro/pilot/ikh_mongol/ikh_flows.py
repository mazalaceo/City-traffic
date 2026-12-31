"""Count, for each turn at this junction, how many trips of the city model's frozen scenario use it.

MODEL ESTIMATES (one morning hour of the scenario), not traffic counts.
Run:  python3 ikh_flows.py path/to/trips_100.rou.xml      -> writes flows.json
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import ikh_junction as J                  # noqa: E402
import pilot_flows                        # noqa: E402

# Edges of the CITY network that mean "arriving at the junction" and "leaving it", per arm.
CITY_IN = {"W": ["1011942248#0"], "E": ["289029091#3"],
           "N": ["680831207#0-AddedOffRampEdge", "680831207#1"], "S": ["-60272146#2", "-60272146#1"]}
CITY_OUT = {"W": ["128946038#0", "128946038#2-AddedOnRampEdge"],
            "E": ["134370617#0", "134370617#2-AddedOnRampEdge"],
            "N": ["1544030724#1"], "S": ["60272146#0", "60272146#2"]}
SLIPS = {"227011159", "845230968"}        # the two right-turn slip roads

if __name__ == "__main__":
    pilot_flows.write(J, HERE, sys.argv[1], CITY_IN, CITY_OUT, SLIPS)
