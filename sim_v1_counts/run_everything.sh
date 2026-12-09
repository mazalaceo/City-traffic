#!/bin/bash
# Rebuilds EVERYTHING from scratch, in order:
#   1. road network (synthetic)          scripts/build_network.py
#   2. traffic from the 2012 counts      scripts/make_demand.py
#   3. calibration grid search           scripts/calibrate.py     (48 SUMO runs)
#   4. scenarios A-E x 5 seeds + repeat  scripts/run_scenarios.py (26 SUMO runs)
#   5. tables, checks and charts         scripts/analyze.py
# Runtime on a 4-core machine: about 30 minutes (see README for the measured time).
# Run with:   bash run_everything.sh
set -e
cd "$(dirname "$0")"
START=$(date +%s)
rm -rf output network demand          # start clean: everything below is regenerated
mkdir -p output network demand
python3 scripts/data_inputs.py        # prints every number read from ../data, writes inputs_used.csv
python3 scripts/build_network.py
python3 scripts/make_demand.py
python3 scripts/calibrate.py
python3 scripts/run_scenarios.py
python3 scripts/analyze.py
END=$(date +%s)
echo "Done in $(( (END - START) / 60 )) min $(( (END - START) % 60 )) s."
echo "Open README.md, results_summary.csv, scenario_chart.png and verification.txt"
du -sh output
