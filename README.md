# City-traffic: an evidence-based traffic plan for Ulaanbaatar

Goal: use simulation to test which changes to roads, signals and public transport
actually reduce congestion in Ulaanbaatar. The main tool is a **whole-city model of the
morning rush hour** in `city/`. It is only useful once it matches real measurements, so it
sits an honest exam on measurements it has never seen before (see `city/README.md`).
The first work was on one corridor (Peace Avenue); that work is kept in `sim_v0_synthetic/`
and `sim_v1_counts/`.

**Status of the city model:** version 3 passed its exam: it reproduces today's rush-hour driving
times on 10 routes it had never seen (median error 11 %). That shows it describes today's traffic
well. It does not yet prove that it predicts the effect of a new road. Use it to compare ideas, not
as a forecast. The live result is always in `city/results/exam.txt`.

## Method

1. Gather data (road network, traffic counts, speeds, trip origins/destinations, signal timings, bus data).
2. Build a model. The corridor work used the free [SUMO](https://eclipse.dev/sumo/) simulator on one road. The city model is a faster, simpler calculation that covers the whole city (`city/`).
3. Calibrate: adjust the model until it reproduces measured speeds and traffic counts.
4. Exam: check the model against measurements it was NOT tuned on.
5. Test improvements (new roads, lane changes, signal timing, fewer car trips) and measure the effect, always as a range.
6. Scale up and turn the evidence into a plan with numbers.

## What is in this repository

| Folder / file | What it is | Status |
|---|---|---|
| `city/` | **Main work.** Whole-city model of the morning rush hour (08:00-09:00) for comparing road projects. Start with `city/README.md`. | Version 3 passed its exam; versions 1 and 2 failed theirs. Good for comparing ideas, not for exact forecasts. |
| `city/test_road.py` | The tool for testing your own road idea. Reads a short scenario file (examples in `city/scenarios/`). | Works. Its answers carry the exam result. |
| `tools/council.py` (run as `./council`) | Asks two outside AI advisers (GPT and Gemini) the same question, lets them criticise each other, and saves the talk. Gemini is Gemini Helium (xhigh); add `--code` for questions about code to get Gemini Neon (high). Gemini runs through Google's Antigravity CLI (`agy`, a program typed in the terminal) on the owner's Google AI Pro subscription; GPT still costs money per question. See the top of the file. | Not in regular use: the owner now runs the board separately. Gemini through `agy` is not yet tested with a real sign-in. Needs an OpenAI key for GPT and an `agy` sign-in for Gemini (once per machine). |
| `CLAUDE.md` | Working rules for the coding assistant: who does what, who runs the board, and the rules that protect the model's exam. | Kept up to date |
| `sim_v0_synthetic/` | First proof of method: a made-up 8 km road shaped like Peace Avenue, with ASSUMED traffic, comparing today's layout with a bus-only lane. | Works and reproduces exactly. Not a model of the real street. |
| `data/` | 3,065 real numbers extracted from published JICA studies and one paper, each with the PDF page it came from. Start with `data/README.md`. | Done for public sources; spot-checked against the source pages |
| `sim_v1_counts/` | Same kind of synthetic road, but with the REAL 2012 Peace Avenue counts as traffic, calibrated against 2012 measured speeds, comparing five options (today, bus lane, bus lane + bus priority at signals, signal retiming, bus lane with violations). | Runs and passes its checks, but does NOT yet reproduce measured speeds (84% too fast eastbound, 39% too slow westbound). Use it to compare ideas, not as a forecast. |

## Quick start

Install the Python packages once:

```bash
pip install -r requirements.txt     # installs SUMO, the city model's tools and the plotting library
```

**Test a road idea on the city model** (read `city/README.md` first):

```bash
python3 city/test_road.py city/scenarios/example_new_bridge.json --quick    # 3 settings: only checks your file works
python3 city/test_road.py city/scenarios/example_new_bridge.json            # full run: 20 settings, writes a result file and a map
python3 city/tests/check_model.py                                            # safety tests for the model
```

**Run the first corridor model (SUMO):**

```bash
cd sim_v0_synthetic
bash run_everything.sh              # builds the road, runs 10 simulations, writes results (about 3 minutes)
```

Then open `sim_v0_synthetic/README.md`, which explains every file and result in plain language.

## Honest limits

Version 1 result in one line: on the model road, retiming the signals helped everyone, while taking a lane for buses only paid off if each bus carried more than about 100 people. Two warnings apply. The "today" signal timings are assumed, so the gain from retiming is measured against a guess, not against the real signals. And the bus-priority rule used is a simple one that starves side streets; a better-tuned rule could behave very differently.

Nothing here is yet a prediction about the real Peace Avenue. The v0 road is synthetic
and its traffic volumes are assumptions. Results become meaningful only after the real
map, real counts and real signal timings are in, and the model matches observed speeds.
The whole-city model uses the real map and real counts, and it matches today's driving
times, but its prediction of a project's effect has never been checked against a real one.
