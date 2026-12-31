"""Count, for each turn at this junction, how many trips of the city model's frozen scenario use it.

These are MODEL ESTIMATES (one morning hour of the scenario), not traffic counts.
Run:  python3 flows.py path/to/trips_100.rou.xml      -> writes flows.json
"""
import collections
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# Edges of the CITY network that mark "arriving at the junction" and "leaving it", per arm.
# The city network has two roads per approach piece and small slip roads; these are all covered.
CITY_IN = {"W": ["1537180319"], "E": ["1537180316", "1537180317", "1537180318"],
           "N": ["1537180295"], "S": ["-430348648#1", "-1326469952"]}
CITY_OUT = {"W": ["1537180312", "1057499912"], "E": ["1057499911", "1326469951"],
            "N": ["-111314589#1"], "S": ["1326469952", "430348648#0"]}
SLIPS = {"111527413#0", "108195270"}    # mapped right-turn slip roads in the city network


def count(path):
    """Return trips per hour for every from-to pair seen, plus how many used the slip roads."""
    arm_in = {e: a for a, es in CITY_IN.items() for e in es}
    arm_out = {e: a for a, es in CITY_OUT.items() for e in es}
    pairs, via_slips, total = collections.Counter(), collections.Counter(), 0
    with open(path) as f:
        for line in f:
            m = re.search(r'<route edges="([^"]*)"', line)
            if not m:
                continue
            total += 1
            edges = m.group(1).split()
            last = -1
            for n, e in enumerate(edges):          # each arrival, then the next exit after it
                if e in arm_in and n > last:
                    for k in range(n + 1, len(edges)):
                        if edges[k] in arm_out:
                            move = arm_in[e] + "-" + arm_out[edges[k]]
                            pairs[move] += 1
                            via_slips[move] += bool(SLIPS & set(edges[n:k + 1]))
                            last = k
                            break
    return pairs, via_slips, total


if __name__ == "__main__":
    import junction as J
    pairs, via_slips, total = count(sys.argv[1])
    sha = hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()
    out = {"note": "MODEL ESTIMATE from the frozen city scenario, one hour; not measured",
           "scenario_file": os.path.basename(sys.argv[1]), "scenario_sha256": sha,
           "scenario_trips": total,
           "per_hour": {m: pairs.get(m, 0) for m in J.MOVEMENTS},
           "forbidden_in_scenario_not_simulated": {m: v for m, v in sorted(pairs.items())
                                                   if m not in J.MOVEMENTS},
           "of_which_used_slip_roads_in_city_network": {m: v for m, v in sorted(via_slips.items()) if v}}
    with open(os.path.join(HERE, "flows.json"), "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(json.dumps(out, indent=1))
