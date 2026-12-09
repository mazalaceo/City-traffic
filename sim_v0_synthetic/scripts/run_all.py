"""
Step 3 + 4: run the simulation for both layouts and several random seeds.

For each (scenario, seed) it runs `sumo` (the command-line simulator, no window)
and saves four output files in output/<scenario>_seed<N>/ :
  tripinfo.xml   - one line per vehicle: when it left, arrived, how long it waited
  summary.xml    - one line per simulated second: how many vehicles are on the road
  edgedata.xml   - per road piece: average speed, waiting time, time lost
  statistics.xml - totals: vehicles loaded/inserted/arrived, teleports, errors
  log.txt        - SUMO's own messages (warnings/errors)
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SEEDS = [int(s) for s in (sys.argv[1:] or ["1", "2", "3", "4", "5"])]
SCENARIOS = {"baseline": "network/baseline.net.xml",
             "buslane": "network/buslane.net.xml"}

# make sure the output folder exists (it is not stored in git because it is big
# and can always be regenerated)
os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
with open(os.path.join(ROOT, "output", "edgedata.add.xml"), "w") as f:
    # one averaging interval for the whole run
    f.write('<additional>\n  <edgeData id="ed" file="edgedata.xml" period="7200" '
            'excludeEmpty="true"/>\n</additional>\n')

for scen, net in SCENARIOS.items():
    for seed in SEEDS:
        out = os.path.join(ROOT, "output", f"{scen}_seed{seed}")
        os.makedirs(out, exist_ok=True)
        # copy the edgeData definition next to outputs so edgedata.xml lands there
        add_ed = os.path.join(out, "edgedata.add.xml")
        with open(os.path.join(ROOT, "output", "edgedata.add.xml")) as src, open(add_ed, "w") as dst:
            dst.write(src.read())
        cmd = ["sumo",
               "--net-file", os.path.join(ROOT, net),
               "--route-files", os.path.join(ROOT, "demand", "routes.rou.xml"),
               "--additional-files", os.path.join(ROOT, "demand", "busstops.add.xml") + "," + add_ed,
               "--begin", "0", "--end", "7200",      # 1 h of departures + up to 1 h to empty
               "--seed", str(seed),
               "--tripinfo-output", os.path.join(out, "tripinfo.xml"),
               "--summary-output", os.path.join(out, "summary.xml"),
               "--statistic-output", os.path.join(out, "statistics.xml"),
               "--log", os.path.join(out, "log.txt"),
               "--time-to-teleport", "300",           # SUMO default; counted and reported
               "--no-step-log", "true"]
        print(f"[{scen} seed {seed}]", flush=True)
        subprocess.run(cmd, check=True, cwd=out)
print("All runs finished.")
