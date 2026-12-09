# City-traffic: an evidence-based traffic plan for Ulaanbaatar

Goal: use simulation to test which changes to roads, signals and public transport
actually reduce congestion in Ulaanbaatar, starting with one corridor (Peace Avenue)
and only scaling up once that one is proven against real measurements.

## Method

1. Gather data (road network, traffic counts, speeds, trip origins/destinations, signal timings, bus data).
2. Build a simulation of one corridor with the free [SUMO](https://eclipse.dev/sumo/) simulator.
3. Calibrate: adjust the model until it reproduces measured speeds and queues.
4. Test improvements (bus lane, signal timing, bus priority) and measure the effect.
5. Scale up and turn the evidence into a plan with numbers.

## What is in this repository

| Folder | What it is | Status |
|---|---|---|
| `sim_v0_synthetic/` | First proof of method: a made-up 8 km road shaped like Peace Avenue, with ASSUMED traffic, comparing today's layout with a bus-only lane. | Works and reproduces exactly. Not a model of the real street. |
| `data/` | 3,065 real numbers extracted from published JICA studies and one paper, each with the PDF page it came from. Start with `data/README.md`. | Done for public sources; spot-checked against the source pages |
| `sim_v1_counts/` | Same kind of synthetic road, but with the REAL 2012 Peace Avenue counts as traffic, calibrated against 2012 measured speeds, comparing five options (today, bus lane, bus lane + bus priority at signals, signal retiming, bus lane with violations). | Runs and passes its checks, but does NOT yet reproduce measured speeds (84% too fast eastbound, 39% too slow westbound). Use it to compare ideas, not as a forecast. |

## Quick start

```bash
pip install -r requirements.txt     # installs SUMO and the Python tools
cd sim_v0_synthetic
bash run_everything.sh              # builds the road, runs 10 simulations, writes results (about 3 minutes)
```

Then open `sim_v0_synthetic/README.md`, which explains every file and result in plain language.

## Honest limits

Version 1 result in one line: on the model road, retiming the signals helped everyone, while taking a lane for buses only paid off if each bus carried more than about 100 people. Two warnings apply. The "today" signal timings are assumed, so the gain from retiming is measured against a guess, not against the real signals. And the bus-priority rule used is a simple one that starves side streets; a better-tuned rule could behave very differently.

Nothing here is yet a prediction about the real Peace Avenue. The v0 road is synthetic
and its traffic volumes are assumptions. Results become meaningful only after the real
map, real counts and real signal timings are in, and the model matches observed speeds.
