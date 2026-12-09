# Peace Avenue traffic simulation – first proof of concept

> **Read this first.** This is a **SYNTHETIC** road, not the real Peace Avenue
> (Enkh Taivny Gudamj). Real map data from OpenStreetMap could not be downloaded
> from the computer this was built on (the network blocked it). And **every traffic
> number is an ASSUMPTION**, not a real count. The point of this folder is to show
> the *method*: build a computer model of a corridor, run it, change one thing,
> and measure the difference fairly. The numbers say nothing reliable about the
> real street until real map data and real counts are put in.

## What this is, in one paragraph

We used **SUMO** (Simulation of Urban MObility), free traffic software made by the
German Aerospace Center (DLR) and used by cities and universities worldwide. SUMO
moves every single car and bus second by second, obeying lanes, traffic lights and
the cars in front. We built a road shaped roughly like Peace Avenue, sent one hour
of morning-peak traffic down it, and measured how long trips took. Then we tested
one idea – **turning the right-hand lane into a bus-only lane** – and compared.

## The model road (synthetic)

| Feature | Value used |
|---|---|
| Length | 8 km, straight, west–east |
| Lanes | 3 each direction on the main road, 2 each direction on side streets |
| Intersections | 14, all with traffic lights, about 540 m apart |
| Speed limit | 50 km/h |
| Traffic lights | fixed-time, 90-second cycle, equal green for main road and side street (ASSUMPTION – SUMO's default) |
| Bus stops | 7 per direction, in the right lane, buses stand 20 s at each |

## The traffic (ALL ASSUMPTIONS – replace with real counts)

Loosely guided by the JICA Ulaanbaatar study (2007–2010): car speeds on main roads
of 25–30 km/h, large bus share. Our baseline average speed came out at ~24 km/h,
which is in the same range – but that is a sanity check, not a validation.

| Traffic | Per hour |
|---|---|
| Cars driving the whole road west → east | 1,100 |
| Cars driving the whole road east → west | 1,300 |
| Cars from each side street (28 side-street entries) | 80 each (30 turn east, 30 turn west, 20 go straight across) |
| Cars from each end of the road leaving at each side street | 10 each |
| **Total cars** | **about 5,200** |
| Buses | 40 per direction (one every 90 s), **80 total** |
| People per car / per bus (only for "person delay") | 1.5 / 50 |

Cars arrive at random moments (like real life), so each run is slightly different.
The "random seed" is a number that fixes the randomness: the same seed gives
exactly the same arrivals, so baseline and bus-lane runs with seed 1 see **identical
traffic**. We ran 5 seeds (1–5) for each and report the average and the spread.

Known weakness of these assumptions: with 5,200 cars × 1.5 people vs 80 buses × 50
people, most *people* in this model travel by car. In real UB, buses carry a much
bigger share. Real counts and bus ridership data would change this.

## Results (5 seeds each, mean; spread in `results_summary.csv`)

| Measure | Baseline | Bus lane | Change |
|---|---|---|---|
| Car average trip time | 14.4 min | 20.0 min | +39% (worse) |
| Bus average trip time | 20.9 min | 20.2 min | −3% (slightly better) |
| Average delay per person | 7.9 min | 11.3 min | +44% (worse) |
| Average speed, all vehicles | 23.7 km/h | 17.2 km/h | −28% |

The difference between seeds is small (e.g. car trip time 14.1–14.6 min in baseline,
19.7–20.4 with the bus lane), so the difference is caused by the bus lane,
not by luck.

**What this means (for this made-up road and these assumed numbers):** taking a lane
from cars made car trips much slower, while buses gained only ~40 seconds,
because buses still have to stop at the same red lights – the lights, not the other
cars, are what slows buses here. In this setup a bus would need to carry about 740
people (impossible) for the bus saving to outweigh the extra car delay. A real study would test a
bus lane **together with** bus priority at traffic lights, use real bus ridership,
and real (probably heavier) congestion, where buses stuck in queues would gain more.
This is exactly the kind of question the model is for – it just needs real data.

**Busiest intersections:** every intersection loses roughly the same time
(~38–49 vehicle-hours per hour in baseline), because the synthetic road is uniform.
J10 is marginally the worst (48.6). On the real street, real geometry and counts
would show which junctions truly are the bottlenecks. See `intersection_delay.csv`.

## Checks we did (`verification.txt`)

- All 10 runs finished with **no errors** and **no "teleports"** (SUMO's emergency
  fix when a car is stuck for 5 minutes – zero means no gridlock).
- In every run, **vehicles that entered = vehicles that arrived** (e.g. 5,340 = 5,340
  for seed 1). The simulation keeps running up to 2 hours so everyone finishes.
- Our averages, calculated from the per-vehicle file, **match SUMO's own totals**
  (within 0.5 s – the tiny gap is rounding).
- Two harmless warnings: one car in each of two bus-lane runs braked harder than
  normal at a side street. This does not affect the results.

## The files

| File / folder | What it is |
|---|---|
| `README.md` | This explanation |
| `run_everything.sh` | One command that rebuilds everything from scratch |
| `results_summary.csv` | **Main result**: each measure, baseline vs bus lane, mean / standard deviation / min / max over 5 seeds, % change |
| `results_per_run.csv` | Same measures for each of the 10 individual runs |
| `intersection_delay.csv` | Time lost by vehicles approaching each of the 14 traffic lights |
| `comparison_chart.png` | Bar chart, baseline (blue) vs bus lane (orange) |
| `verification.txt` | The automatic checks and their PASS/MATCH results |
| `scripts/build_network.py` | Draws the road and runs `netconvert` |
| `scripts/make_demand.py` | Writes the traffic (all assumptions at the top of the file) |
| `scripts/run_all.py` | Runs `sumo` for each scenario and seed |
| `scripts/analyze.py` | Reads the outputs, checks them, writes CSVs and chart |
| `network/corridor.nod.xml` | The "nodes": the points (intersections and road ends) with x/y in metres |
| `network/baseline.edg.xml`, `buslane.edg.xml` | The "edges": road pieces between points, with lanes and speed. The bus-lane one marks lane 0 (right lane) as `allow="bus emergency"` |
| `network/baseline.net.xml`, `buslane.net.xml` | The finished road networks SUMO drives on (made by netconvert) |
| `demand/routes.rou.xml` | Vehicle types, car flows and the two bus lines |
| `demand/busstops.add.xml` | Bus stop positions |
| `output/<scenario>_seed<N>/` | Raw SUMO output for each run (see below) |

Inside each `output/..._seedN/` folder:
- `tripinfo.xml` – one line per vehicle: departure, arrival, trip time (`duration`), time standing still (`waitingTime`), time lost compared to driving freely (`timeLoss`).
- `summary.xml` – one line per simulated second: vehicles on the road, arrived so far, average speed.
- `edgedata.xml` – per road piece: average speed, waiting and time lost.
- `statistics.xml` – totals: vehicles loaded / inserted / arrived, teleports.
- `log.txt` – SUMO's warnings and errors.

## What each SUMO command does

1. **`netconvert`** (in `build_network.py`) – takes our simple list of points and road
   pieces and builds a full road network: lane connections at every junction (which
   lane may turn where) and the traffic-light programmes. Options we used:
   `--tls.default-type static` (fixed-time lights), `--tls.cycle.time 90`
   (90-second cycle), `--no-turnarounds` (no U-turns).
2. **`sumo`** (in `run_all.py`) – the simulator itself, without a window. Main options:
   `--net-file` (the road), `--route-files` (the traffic), `--additional-files`
   (bus stops + the per-road measurement), `--end 7200` (simulate 2 hours: 1 hour of
   departures and up to 1 more hour for everyone to finish), `--seed` (the random
   seed), and `--tripinfo-output`, `--summary-output`, `--statistic-output` (the
   result files).

## How to rerun or change it

You need Python 3 and SUMO (`pip install eclipse-sumo traci sumolib matplotlib`).

```bash
bash run_everything.sh          # rebuild + rerun everything (~3 minutes)
```

- **Change the traffic:** edit the numbers at the top of `scripts/make_demand.py`.
- **Change the bus-lane idea:** edit `scripts/build_network.py`.
- **See it move:** `sumo-gui -n network/baseline.net.xml -r demand/routes.rou.xml -a demand/busstops.add.xml`
  opens a window where you can watch the cars (needs a computer with a screen).

## Next steps to make it real

1. Download the real Peace Avenue from OpenStreetMap (SUMO's `osmWebWizard.py` does
   this in a few clicks on a normal internet connection) and check lanes and turn
   rules against reality.
2. Get real **turning counts** per intersection and the **real signal timings** from
   the UB traffic control centre, plus bus timetables and ridership.
3. Calibrate: adjust until the model's speeds and queues match measured ones
   (e.g. GPS travel times on Peace Avenue).
4. Only then test improvements (bus lane + signal priority, signal re-timing,
   green waves) and present the numbers.
