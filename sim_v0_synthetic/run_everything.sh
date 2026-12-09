#!/bin/bash
# Rebuilds everything from scratch: network -> demand -> 10 simulations -> results.
# Takes about 3 minutes. Run with:  bash run_everything.sh
set -e
cd "$(dirname "$0")"
python3 scripts/build_network.py
python3 scripts/make_demand.py
python3 scripts/run_all.py 1 2 3 4 5
python3 scripts/analyze.py
echo "Done. Open results_summary.csv, comparison_chart.png and verification.txt"
