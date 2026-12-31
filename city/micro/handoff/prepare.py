"""Write the demand files of each arm (same trip ids and departure times)."""
import json
import re
import sys

sys.path.append("/home/user/City-traffic/city/micro/network/working_v2")
import control      # noqa: E402  (read-only use of its functions)
import loadtest     # noqa: E402

S = "/tmp/claude-0/s/745594638849/scratchpad"
BENCH, NEW, OUT = S + "/diag2/bench", S + "/dev/streets/v24", S + "/dev/learn/v24"
CAR = re.compile(r'<(?:vehicle|trip) id="([^"]+)"[^>]*depart="([^"]+)"')

for seed in (42, 7):
    n_file = f"{OUT}/N_s{seed}.rou.xml"
    loadtest.sample(NEW + "/routes.rou.xml", n_file, 0.3, seed)
    n = {a: float(d) for a, d in CAR.findall(open(n_file).read())}
    frozen = control.frozen_trips(BENCH + "/trips_100.rou.xml", set(n))
    f_file = f"{OUT}/F_s{seed}.trips.xml"
    with open(f_file, "w") as f:
        f.write("<routes>\n" + "".join(f'<trip id="{c}" depart="{d}" from="{a}" to="{b}"/>\n'
                                       for c, d, a, b in frozen) + "</routes>\n")
    ff = {c: float(d) for c, d, _, _ in frozen}
    ref = {a: float(d) for a, d in CAR.findall(open(f"{S}/dev/streets/diag/v24A_s{seed}/trips.xml").read())}
    print(seed, len(n), len(ff), "same ids:", set(n) == set(ff) == set(ref),
          "same departures:", all(abs(n[k] - ff[k]) < 0.01 for k in n))
    for arm, net, trips in (("F", BENCH + "/net.xml.gz", f_file), ("N", NEW + "/working.net.xml.gz", n_file)):
        with open(f"{OUT}/{arm}_s{seed}.json", "w") as f:
            json.dump(dict(net=net, trips=trips, seed=seed, days=20, keep_raw_days=5), f, indent=1)
# the diagnosis arm: v24 map with the frozen trip ends (only used if N fails)
with open(f"{OUT}/D_s42.json", "w") as f:
    json.dump(dict(net=NEW + "/working.net.xml.gz", trips=S + "/dev/streets/diag/v24A_s42/trips.xml", seed=42,
                   days=20, keep_raw_days=5), f, indent=1)
