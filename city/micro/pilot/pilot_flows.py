"""Shared by every pilot junction: count, for each turn, how many trips of the city model's
frozen scenario use it. These are MODEL ESTIMATES (one morning hour of the scenario), not counts."""
import collections
import hashlib
import json
import os
import re


def count(path, city_in, city_out, slips):
    """Return trips per hour for every from-to pair seen, plus how many used the slip roads.
    city_in / city_out: {arm: roads of the CITY network that mean "arriving" / "leaving"}."""
    arm_in = {e: a for a, es in city_in.items() for e in es}
    arm_out = {e: a for a, es in city_out.items() for e in es}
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
                            via_slips[move] += bool(set(slips) & set(edges[n:k + 1]))
                            last = k
                            break
    return pairs, via_slips, total


def write(J, folder, path, city_in, city_out, slips):
    """Count and save as folder/flows.json."""
    pairs, via_slips, total = count(path, city_in, city_out, slips)
    with open(path, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    out = {"note": "MODEL ESTIMATE from the frozen city scenario, one hour; not measured",
           "scenario_file": os.path.basename(path), "scenario_sha256": sha,
           "scenario_trips": total,
           "per_hour": {m: pairs.get(m, 0) for m in J.MOVEMENTS},
           "forbidden_in_scenario_not_simulated": {m: v for m, v in sorted(pairs.items())
                                                   if m not in J.MOVEMENTS},
           "of_which_used_slip_roads_in_city_network": {m: v for m, v in sorted(via_slips.items()) if v}}
    with open(os.path.join(folder, "flows.json"), "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(json.dumps(out, indent=1))
