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

## Quick start

```bash
pip install -r requirements.txt     # installs SUMO and the Python tools
cd sim_v0_synthetic
bash run_everything.sh              # builds the road, runs 10 simulations, writes results (about 3 minutes)
```

Then open `sim_v0_synthetic/README.md`, which explains every file and result in plain language.

## Honest limits

Nothing here is yet a prediction about the real Peace Avenue. The v0 road is synthetic
and its traffic volumes are assumptions. Results become meaningful only after the real
map, real counts and real signal timings are in, and the model matches observed speeds.
