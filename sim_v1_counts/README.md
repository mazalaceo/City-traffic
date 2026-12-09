# Peace Avenue traffic simulation – version 1 (real 2012 counts, synthetic road)

> **Read this first.**
> - **The road is SYNTHETIC.** It is a straight model road with 7 traffic lights,
>   *shaped like* a stretch of Peace Avenue (Enkh Taivny Gudamj). It is **not** the
>   real street map. A real map could not be downloaded on the computer this was built on.
> - **The traffic is REAL, from 2012.** The numbers of vehicles entering the road come from
>   the JICA traffic counts of Monday 30 April 2012 (files in `../data/`). The
>   speeds we try to match come from the 2012 JICA travel-time survey.
> - **Many other things are ASSUMPTIONS.** These include the traffic-light timings, bus stops,
>   how many people ride a bus, and driver behaviour. Each one is listed and labelled below.
> - **The model does not fully reproduce the 2012 observed speeds** (see
>   [Calibration](#4-calibration-how-well-does-the-model-match-2012)). Use the results to
>   compare the ideas with each other on this model road. They are not forecasts for the real street.

---

## Contents

1. [What this is, in one paragraph](#1-what-this-is-in-one-paragraph)
2. [What changed from version 0, and why](#2-what-changed-from-version-0-and-why)
3. [Every input: observed or assumed](#3-every-input-observed-or-assumed)
4. [Calibration: how well does the model match 2012?](#4-calibration-how-well-does-the-model-match-2012)
5. [The five scenarios](#5-the-five-scenarios)
6. [Results](#6-results)
7. [Delay per person and the "break-even" bus occupancy](#7-delay-per-person-and-the-break-even-bus-occupancy)
8. [Checks (verification.txt)](#8-checks-verificationtxt)
9. [What this does and does NOT show](#9-what-this-does-and-does-not-show)
10. [Problems found in the data](#10-problems-found-in-the-data)
11. [The data that would most improve the model](#11-the-data-that-would-most-improve-the-model)
12. [How to run it, step by step](#12-how-to-run-it-step-by-step)
13. [Every file explained](#13-every-file-explained)

---

## 1. What this is, in one paragraph

We use **SUMO** (Simulation of Urban MObility). SUMO is free traffic software from the German
Aerospace Center that moves every car and bus second by second. Each vehicle obeys lanes, traffic
lights and the vehicle in front.

We built a model road with 7 signalised junctions. We fed it the **counted** morning traffic of
Peace Avenue for 07:00–10:00 on 30 April 2012. We then adjusted a few unknown settings (traffic-light
timing, driver caution) so that the model's speeds and flows come as close as possible to what was
measured in 2012. This step is called *calibration*.

Next we tested four ideas against that baseline:
- a bus-only lane;
- a bus lane with bus priority at traffic lights;
- re-timed traffic lights;
- a bus lane that 20% of drivers ignore.

Every idea uses the **same traffic** and the **same 5 random seeds**, so the differences come from
the idea itself, not from luck.

---

## 2. What changed from version 0, and why

Version 0 (`../sim_v0_synthetic/`) showed the *method* with made-up traffic. Version 1 keeps
the method and the style but replaces made-up numbers with real data wherever data exist.

| Topic | Version 0 | Version 1 | Why |
|---|---|---|---|
| Traffic volumes | All invented (1,100 / 1,300 cars per hour) | **2012 TC-7 hourly counts** on Peace Ave, read by code from `data/traffic_counts.csv` | Real data were available |
| Vehicle types | Cars + buses only | Car, minibus, large bus, light truck, heavy truck, in the **counted 2012 mix** | Real data |
| Turning at junctions | Invented | **2012 turning counts at IS-3 (Peace Ave × Narni St)**, used at every junction | Only real turning data available (see assumptions) |
| Time simulated | 1 hour | 07:00–10:00 traffic, simulated until 12:00. 07–08 fills the road ("warm-up"), **08–09 is measured** | Starting with an empty road gives wrong (too fast) results |
| Road | 8 km, 14 junctions, 90 s cycles | 4.5 km, 7 junctions, 620 m apart. Left-turn pockets and right turn on red | 2 blocks = 1.24 km = the surveyed Sapporo–Narni segment. Turn lanes were needed to carry the counted turns (Section 3) |
| Signals | SUMO default | Calibrated green share and cycle, **uncoordinated** (2007 report: isolated fixed-time, no coordination) | Data on signal type exists, but not timings |
| Calibration | None | Grid search against the **2012 travel-time survey**, all 24 combinations logged | Needed before results can mean anything |
| Scenarios | Baseline vs bus lane | A baseline, B bus lane, C bus lane + signal priority, D retiming, E bus lane with violations | As specified |
| Seeds | 5 | 5 per scenario + 2 separate seeds for calibration | Same |
| Vehicles stuck waiting to enter | Not counted | **Counted in delay** (SUMO "departDelay"). Vehicles never inserted or never finished are reported | Otherwise a scenario can look good by keeping cars *out* of the network |
| Person delay | One assumed bus load (50) | A **range** of bus loads (10–100), plus the **break-even** load | Bus occupancy was never surveyed |
| Parameters | Spread across scripts | **One file, `config.py`**. Every number has a source tag: `observed` + record ids, or `ASSUMPTION` + reason | Transparency |

### Deviations from the original design (and why)

These are places where the plan had to change once the model met the data:

1. **Flow balancing uses "the smaller of leaving and joining".** At every junction the
   number of vehicles joining Peace Avenue from side streets equals the number leaving it.
   That keeps the main-road flow equal to the TC-7 count on every block. At IS-3 these two
   numbers differ: 08–09 eastbound, 958 leave and 665 join; westbound, 243 leave and 701 join.
   Per direction we use the **smaller** one.
   - Our first try used "joining = observed leaving". That sent 728 left turns per hour out of a
     north side street, where only 535 were counted, and the model jammed.
2. **Right turn on red (after stopping) was added.** IS-3 carried 916 eastbound right turns in
   one hour. One kerb lane cannot carry that on Peace Avenue's green alone. The real junction
   must have a slip lane or allow turning on red. Without this, the model gridlocked.
3. **80 m left-turn pockets and a 6-second protected left-turn arrow were added.** Without
   them, left-turners waited forever for a gap in ~2,400 oncoming vehicles per hour, blocked a
   through lane, and the model gridlocked (thousands of "teleports").
4. **Calibration is compared with 09:00–10:00, not 08:00–09:00.** The 2012 travel-time survey's
   morning runs were made 09:00–11:00. Our counted traffic ends at 10:00, so we compare the
   09–10 part. Results are reported for 08–09, the hour with the best counts.
5. **The calibration grid starts at a green share of 0.55**, not lower. Exploratory runs showed
   that less green for Peace Avenue cannot carry the eastbound count at all.
6. **Bus priority (C) always leaves the side street at least 20 s of green.** We first used 12 s.
   That starved the side streets (802 "early greens" in one run), so we raised it.
7. **Minibuses do not use the bus lane.** The data do not say whether they may, or where they stop.

---

## 3. Every input: observed or assumed

**Observed** = read from `../data/` (record id shown; the code reads them by id and checks the
row is the expected one). **Assumed** = our choice, labelled `ASSUMPTION` in `config.py`
together with the reason. `inputs_used.csv` lists every single data value the code read.

### Observed (from `../data/`)

| Input | Value | Record ids | Year |
|---|---|---|---|
| Vehicles per hour on Peace Ave at TC-7, eastbound (W→E), 07/08/09 h | 1,762 / **2,622** / 2,432 | TC01114, TC01117, TC01120 | 2012 (30 Apr) |
| Same, westbound (E→W) | 1,171 / **1,997** / 2,154 | TC01115, TC01118, TC01121 | 2012 |
| Vehicle mix, eastbound: car / minibus / large bus / light truck / heavy truck | 84.1% / 5.6% / 4.1% / 5.3% / 0.9% | TC01159–TC01173 (16-hour class totals) | 2012 |
| Vehicle mix, westbound | 87.7% / 4.1% / 3.5% / 4.0% / 0.7% | TC01174–TC01188 | 2012 |
| Turning movements at IS-3 (Peace Ave × Narni St), per hour 07, 08, 09 | 14 movements per hour | TC01865–TC01908 | 2012 |
| Calibration target, eastbound (Sapporo → Narni, 1.21 km) | 0.14 h = **8.6 km/h** (1 run) | TS00156 | 2012 |
| Calibration target, westbound (Narni → Sapporo, 1.27 km) | 0.04 h, 0.04 h = **31.8 km/h** (2 runs) | TS00151, TS00152 | 2012 |
| Peace Ave car speeds, context only (not calibrated to) | 25.4 / 25.7 km/h | TS00056, TS00058 | 2007 |
| Lanes on Peace Ave | "6 lanes" → read as 3 per direction (our interpretation) | PG00002, PG00003 | 2019 |
| Signals were isolated fixed-time, not coordinated | → baseline has random, uncoordinated offsets | SP00098 | 2007 |
| Example signal cycle length | 120 s → calibration searches 100–140 s | SP00088 | 2021 |
| Saturation flow (JICA's own assumption) | 2,000 per lane per hour → used for D's green split | SP00083 | 2021 |
| Bus lane described only in 2021 sources | → **2012 baseline has no bus lane** | PT00007, PG00014 | 2021 |
| Right-turning cars may enter the bus lane | → bus lane opens to all in the last 80 m | PG00014 | 2021 |
| Bus-lane fines (465,799 in 2019) | motivates scenario E; gives a count, not a share | PT00017 | 2019 |

### Assumed (no data; labelled `ASSUMPTION` in `config.py`)

| Input | Value used | Comment |
|---|---|---|
| **Road shape** | Straight, 7 junctions 620 m apart, 400 m ends, 300 m side streets | SYNTHETIC |
| Side-street lanes | 2 per direction | |
| Speed limit | 50 km/h | |
| **IS-3 turning proportions used at all 7 junctions** | Yes | Only IS-3 has published counts. Narni St is a big junction, so this probably **overstates** turning elsewhere |
| Flow balancing | Joining = leaving = smaller of the two IS-3 values | See Section 2 |
| Hourly vehicle mix | Same as the 16-hour mix every hour | Hourly class split is in the report but was not extracted |
| U-turns | Treated as going straight | 1–3% of traffic |
| Right turn on red, left pockets, 6 s left arrow | Yes | Needed to carry counted turns; real layout unknown |
| Yellow / all-red | 3 s / 2 s | Common practice |
| **Signal timings** | Calibrated (Section 4). Offsets uncoordinated, drawn once with fixed seed 2012 | No 2012 plans published |
| Bus stops | 1 per block per direction, 200 m after the junction, 45 m long; 20 s stop | No stop or dwell data |
| Large buses | Run the whole corridor, evenly spaced, number = counted large-bus share | No route data |
| Vehicle sizes and acceleration | Typical values; SUMO defaults otherwise | |
| Driver gap `tau` | Calibrated: 1.0 s or 1.3 s | |
| Warm-up / measured hour | 07–08 / 08–09 | |
| Bus-priority rule (C) | Bus within 120 m asks; green held up to 15 s per cycle, or side green ended early (after ≥ 20 s) | |
| Green-wave speed (D) | 35 km/h | |
| Violating drivers (E) | 20% of cars | Only a count of fines exists |
| **People per vehicle** | Car 1.5 (range 1.2–2.0), truck 1, minibus 10, large bus **10–100 (range, never surveyed)** | 2007 data give *daily boardings* per bus (PT00036/38, PT00044/46), not on-board load |
| GEH acceptance | < 5 | Standard (UK DMRB) |
| Seeds | 1–5 scenarios, 101–102 calibration | |

### How the traffic is generated (`scripts/make_demand.py`)

- **Main road:** at both ends, vehicles enter at the TC-7 hourly rate minus the large buses,
  which are added separately at even intervals.
- **Leaving and joining:** at each junction a share of main-road vehicles turns off right or
  left (IS-3 proportions × balance rule). The same number joins from the side streets, so the
  main-road flow stays at the TC-7 count on every block.
- **Crossing traffic:** side-street vehicles crossing Peace Avenue straight over are added, using
  the IS-3 cross-street ratio.
- **Random arrivals:** each vehicle's arrival time is random (Poisson, like real traffic). Its
  type is drawn from the counted mix. Each seed gives a different but realistic pattern.
- **Same traffic for every scenario:** scenarios A–E use exactly the same vehicle list for a given seed.
- **Totals:** about 30,700 vehicles per run (07–10). For 08–09 that is 11,973 vehicles,
  including 177 large buses (`demand/demand_summary.csv`).
- **Virtual counter:** a detector sits where TC-7 is (mid-block J4–J5). It checks that the model
  really carries the counted flow.

---

## 4. Calibration: how well does the model match 2012?

**What we adjusted (only three knobs):**
1. Peace Avenue's share of the green time: 0.55, 0.60, 0.65 or 0.70.
2. Cycle length: 100, 120 or 140 s.
3. Driver gap `tau`: 1.0 s (SUMO default) or 1.3 s (more cautious drivers, lower capacity).

**How:**
- Every combination (4 × 3 × 2 = 24) was run with 2 fixed seeds, 48 runs in total.
- Every result is in `calibration_log.csv`.
- We measured cars driving the 1.24 km model segment J3 → J5, stop line to stop line, entering
  09:00–10:00. J3 stands in for Sapporo and J5 for Narni St.
- We turned the survey's travel times into speeds: speed = km ÷ hours.

**The rule for choosing:**
- First, the model must carry the counted flow: GEH < 5 at TC-7 in both directions.
- Among those, pick the smallest speed error.

> **What is GEH?** A standard traffic-engineering score for "is the model's hourly count
> close enough to the real count?". GEH = √(2 × (model − count)² ÷ (model + count)). It is like a
> percentage error that is fairer to big and small roads alike. **Below 5 is considered a good match.**
> For example, 2,411 vs 2,622 counted gives GEH 4.2.

**Result. Chosen: green share 0.55, cycle 140 s, tau 1.0 s.** Only 3 of the 24 combinations passed GEH < 5.

| Direction | Observed 2012 | Model (2 seeds) | Error | TC-7 flow 08–09, model vs count | GEH |
|---|---|---|---|---|---|
| Eastbound (Sapporo → Narni) | **8.6 km/h** (1 run; 8.3–9.0 allowing for rounding) | **15.9 km/h** (15.0, 17.0) | +84% | 2,411 vs 2,622 | 4.2 ✓ |
| Westbound (Narni → Sapporo) | **31.8 km/h** (2 runs; 28–36 allowing for rounding) | **19.3 km/h** (21.1, 17.8) | −39% | 1,890 vs 1,997 | 2.4 ✓ |

![Calibration chart](calibration_chart.png)

### Plain statement: the observed speeds could NOT be reproduced

The model carries the right number of vehicles, but its speeds are wrong in both directions.
- The real eastbound trip was much slower than the model.
- The real westbound trip was much faster than the model.

**Why we think this happens:**
- **In 2012, eastbound was jammed and westbound was free-flowing on the same morning.** The only
  way to make the model's eastbound trip as slow as 8.6 km/h is to make the road oversaturated.
  - With tau 1.3 s, the model *did* reach ~8.8 km/h eastbound.
  - But an oversaturated road can no longer pass 2,622 vehicles per hour: the TC-7 GEH rose to
    about 10.
  - The counted flow and the slow measured speed cannot both be matched with one set of
    plausible settings on this synthetic road.
- **The real cause of the eastbound slowness is probably the junction layout, which the model
  does not have.** The segment starts at the **Sapporo roundabout** (in 2012 a roundabout, not a
  traffic light) and ends at the very busy Narni St junction.
- **The same signal settings apply to all junctions and both directions.** Real junctions differ.
- **The westbound target rests on two 1-digit numbers.** 0.04 h could mean anything from 2.1 to
  2.7 minutes. The eastbound target is a single run.
- The survey ran 09:00–11:00. The model compares 09:00–10:00.

**A closer speed fit was rejected.** 0.55 / 100 s / 1.0 gave 11.2 and 26.2 km/h, a much closer
speed match. But eastbound GEH was 5.7: the model was not carrying the counted traffic. We chose
to match the counts, which are the more reliable data (full-day machine/manual counts vs 1–2 car
runs). This is a judgement call; it is logged in `calibration_log.csv`.

**What follows from this:** the baseline is a plausible congested corridor carrying the
real 2012 volumes. It is **not** a validated replica of 2012 Peace Avenue speeds.

---

## 5. The five scenarios

All use the calibrated settings, the same traffic and seeds 1–5.

| | Scenario | What changes |
|---|---|---|
| **A** | Baseline (2012) | No bus lane (no source shows one in 2012). Uncoordinated fixed-time lights, 140 s cycle, Peace Ave 67 s green, side street 54 s |
| **B** | Bus lane | The kerb lane (lane 0) of Peace Avenue is bus-only in both directions, 100% respected. In the last 80 m before each junction it is open to all, so cars can turn right (as in PG00014) |
| **C** | Bus lane + bus priority at lights | As B, plus *transit signal priority*: a large bus within 120 m of a light asks for priority. If Peace Ave has green, it is held up to 15 s longer per cycle. If the side street has green and has had at least 20 s, it is ended early. Simplest common form; implemented through SUMO's remote control (TraCI) |
| **D** | Signal retiming only | No bus lane. Green split matched to demand with Webster's method: Peace Ave share 0.631 (76 s green vs 45 s). Offsets give an **eastbound green wave** at 35 km/h. Eastbound is the heavier direction; a two-way wave is impossible with 620 m blocks and a 140 s cycle |
| **E** | Bus lane, 20% violation | As B, but 20% of cars ignore the bus lane |

---

## 6. Results

Means of 5 seeds, with the **lowest–highest of the 5 seeds** in brackets.
- **Measured hour:** all vehicles *planned* to start 08:00–09:00.
- **Trip times:** whole-road trips from one end to the other (4.5 km), **including time waiting to
  enter the road**.
- **Delay:** time lost compared with driving freely, plus time waiting to enter. Bus stop dwell
  time is not counted as delay.

| Measure | A Baseline | B Bus lane | C Bus lane + priority | D Retiming | E Bus lane, 20% violate |
|---|---|---|---|---|---|
| Car whole-road trip, eastbound (min) | 13.1 [12.2–13.9] | 36.3 [32.6–38.0] **+177%** | 9.1 [8.2–9.4] −30% | **8.1** [8.0–8.1] −38% | 30.2 [29.0–33.0] +130% |
| Car whole-road trip, westbound (min) | 10.3 [10.1–10.5] | 15.0 [13.3–16.8] +46% | **7.8** [7.6–8.3] −24% | 9.1 [9.0–9.2] −12% | 11.6 [10.9–12.9] +13% |
| Bus whole-road trip, eastbound (min) | 24.8 [23.0–26.7] | 12.3 [12.2–12.4] −50% | **9.4** [9.2–9.6] −62% | 16.7 [16.3–17.3] −33% | 21.2 [20.4–22.1] −15% |
| Bus whole-road trip, westbound (min) | 14.2 [14.0–14.3] | 11.4 [11.3–11.5] −20% | **9.1** [9.1–9.3] −35% | 10.0 [9.8–10.2] −29% | 12.9 [12.8–13.0] −9% |
| Average delay per car, all cars incl. side streets (min) | **3.8** [3.5–4.3] | 10.7 [10.3–11.1] | 18.4 [16.8–19.4] | 3.9 [3.8–4.3] | 7.6 [7.1–8.4] |
| Average delay per large bus (min) | 12.6 [11.6–13.8] | 4.0 [3.9–4.0] | **1.2** [1.2–1.4] | 6.1 [5.9–6.4] | 9.9 [9.3–10.4] |
| Average wait to enter the road, all vehicles (min) | **0.4** [0.3–0.5] | 4.3 [3.9–5.1] | 13.0 [11.4–14.0] | 1.0 [0.9–1.2] | 2.0 [1.6–2.7] |
| Average speed while on the road (km/h) | 20.5 | 14.2 | 16.0 | **22.5** | 15.1 |
| Vehicles passing TC-7 08–09, eastbound (count 2,622) | 2,385 | 1,949 | 1,887 | 2,366 | 2,035 |
| Vehicles passing TC-7 08–09, westbound (count 1,997) | 1,947 | 1,818 | 1,713 | 1,965 | 1,911 |
| Vehicles finishing their trip 08–09 (throughput) | **11,031** | 9,694 | 9,249 | 10,993 | 10,199 |
| Vehicles never let in / never finished by 12:00 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Teleports per run (stuck vehicles moved by SUMO) | 0 | 4.8 | 0 | 0 | 2.4 |

The seed-to-seed spread is small compared with the differences between scenarios, except where
noted. All differences listed above are larger than the spread.

![Scenario chart](scenario_chart.png)

**What happens, in plain words (on this model road):**
- **B, bus lane.** Buses get much faster: 50% eastbound, 20% westbound. But cars lose a third of
  their road. Eastbound, the busier direction, the remaining 2 lanes cannot carry ~2,500 vehicles
  per hour plus the heavy right-turn traffic, which must now merge into the kerb lane in the last
  80 m. Queues build back to the road ends; vehicles wait to get in; throughput falls by 12%.
- **C, bus lane + priority.** Buses are fastest of all: delay 1.2 min instead of 12.6. Corridor
  cars *also* get faster, because "early green" for a bus shortens the side-street green, so
  Peace Avenue gets more green overall. **The side streets pay:** vehicles wait on average 13
  minutes to enter, and overall car delay is the worst of all scenarios. With 177 buses per hour,
  priority is requested almost every cycle at every junction (seed 1: ~700 early greens and
  ~320 green extensions over the morning). This is too often for this simple
  rule to be "free".
- **D, retiming.** No bus lane, but Peace Ave gets the green share its traffic needs, and
  eastbound lights are timed as a green wave. Eastbound car trips fall by 38%, buses gain 29–33%,
  and the average car delay stays the same as A. **On this model road, D is the only scenario
  that is better or equal for almost everyone.**
- **E, violations.** With 20% of cars in the bus lane, buses keep only about a third of B's
  gain. Cars do a little better than in B but still much worse than in A.

---

## 7. Delay per person and the "break-even" bus occupancy

Bus occupancy was **never surveyed**, so we report total delay per person for a range of bus
loads: 10–100 people per large bus. Assumed occupancies: 1.5 per car, 10 per minibus, 1 per
truck. File: `person_delay.csv`.

| Average delay per person (min), car = 1.5 | A | B | C | D | E |
|---|---|---|---|---|---|
| 10 people per bus | 4.5 | 10.3 | 17.4 | **4.1** | 8.1 |
| 40 people per bus | 5.9 | 9.2 | 14.5 | **4.5** | 8.4 |
| 100 people per bus | 7.7 | 7.8 | 11.0 | **4.9** | 8.8 |

**Break-even occupancy** answers this question: how many people must ride each large bus for the
scenario to cause the *same total person delay* as baseline A? Above that number, the scenario is
better. Formula: extra hours lost by non-bus travellers ÷ hours saved per bus. File: `break_even.csv`.

| Scenario | Car 1.2 people | Car 1.5 people | Car 2.0 people | Spread over seeds (car 1.5) |
|---|---|---|---|---|
| B Bus lane | 90 | **104** | 127 | 89–125 |
| C Bus lane + priority | 144 | **167** | 205 | 150–195 |
| D Retiming | 3 | **3** | 3 | – |
| E Bus lane, 20% violate | 169 | **194** | 235 | 117–247 |

How to read it:
- **B:** a large bus would need to carry more than ~100 people *on average over the whole hour*
  for the bus lane to pay off on this model road. Crush-loaded UB buses may reach that, but an
  average that high is unlikely.
- **C and E:** would need impossible loads.
- **D:** costs non-bus users only ~55 person-hours (+4%) while saving buses ~19 vehicle-hours.
  Any bus with more than 3 people makes D a net gain.

---

## 8. Checks (`verification.txt`)

All checks are run automatically by `scripts/analyze.py`.

1. **Every vehicle accounted for: PASS in all 26 runs.** Planned = loaded = inserted = arrived
   (e.g. 30,661 in A seed 1). Nobody was left waiting or still driving at 12:00. No SUMO errors.
   Warnings, mostly "emergency braking", run at 40–70 per run among ~30,700 vehicles.
2. **Teleports:**
   - A, C and D: 0.
   - B: 24 in 5 runs; E: 12 in 5 runs. That is ≤ 0.016% of vehicles: no gridlock.
   - One collision in one B run, reported separately (SUMO handles it by removing the vehicle).
3. **Our averages match SUMO's own totals** in all 26 runs (trip time, waiting to enter,
   time lost, vehicle count; within 0.1 s).
4. **GEH at the virtual TC-7 detector, 08–09:**
   - A: all 5 seeds GEH < 5 westbound. Eastbound 4.3–5.0 (seed 5 is 5.0, on the limit).
   - D: similar (3 of 5 eastbound seeds below 5).
   - B, C and E: GEH 11–17 eastbound. This is expected and *is a result*: the bus lane leaves
     too little room to carry the 2012 count.
5. **Determinism:** baseline seed 1 was run twice. The output files are byte-for-byte identical
   (apart from the header with date and folder name), and every computed measure is identical.
   Across two complete clean runs, all results were identical except scenario C, the bus-priority
   runs controlled live from Python: total non-bus person delay differed by about 1 hour in 7,000
   (0.01%). No rounded figure in this README changed.
6. **Calibration** summary (Section 4).

---

## 9. What this does and does NOT show

**It does show** (for a straight 7-junction road carrying Peace Avenue's 2012 morning volumes,
vehicle mix and Narni-St-style turning):
- The method works end to end with real counts. Every number is traceable to a record id or a
  labelled assumption.
- At these volumes, **taking one of three lanes from general traffic is a big capacity cut** that
  pushes queues back to the road ends. Unless buses carry ~100+ people on average, the bus lane
  increases total person delay.
- **Signal priority for 177 buses per hour, done naively, mostly moves delay to the side streets.**
- **Better signal timing (D) looks like a "no-regret" first step:** good for buses, good for
  corridor cars, roughly neutral for side streets.
- Violations remove most of a bus lane's benefit to buses.

**It does NOT show:**
- **Anything about specific real junctions, queues or travel times on the real Peace Avenue.**
  The road is synthetic, and the model does not reproduce the 2012 survey speeds (eastbound too
  fast, westbound too slow).
- **The effect of today's bus lane.** Traffic in 2012 differs from today's. Demand is fixed:
  nobody switches to the bus, changes route or changes departure time when a bus lane is added.
  In reality some would, which could help B/C.
- **Real bus operations.** Stop locations, dwell times, bunching, minibuses in the bus lane and
  bus routes joining mid-corridor are all assumed or absent.
- **What a well-designed bus priority would do.** Real TSP systems use conditional priority (only
  for late buses), compensation for side streets, or queue jumps. We tested only the simplest rule.
- **Pedestrians, parking, U-turn slots, roadside friction:** none are modelled.
- **Exact numbers:** treat the percentages as *direction and rough size* on a model road,
  not as forecasts.

---

## 10. Problems found in the data

- **Route labels in the travel-time survey are confusing.** TS00151/52/56 are labelled "IS-2 to
  IS-1" / "IS-1 to IS-2". The count annex uses IS-1/IS-2 for *other* intersections. We used the
  written location names (Sapporo roundabout ↔ Narni St) and the printed segment lengths.
- **Sapporo was a roundabout in 2012** (signalised later). Our model has signals everywhere.
- **The survey morning period is 09:00–11:00**, but the hourly counts we use end at 10:00.
- **Travel times are rounded to 0.01 h (36 s).** At 0.04 h that is ±12%. The eastbound target is
  one run; westbound is two. That is very thin for calibration.
- **IS-3 counts are not balanced:** vehicles joining ≠ leaving Peace Ave in each direction (e.g.
  eastbound 958 leave, 665 join). The IS-3 eastbound approach (2,661) matches TC-7 (2,622), but
  westbound does not (1,764 vs 1,997).
- **"6 lanes" (PG00002/3)** does not say whether it is the total for both directions.
- **Left-turn lanes:** PG00005 shows dedicated left lanes at one junction, PG00006 none at another.
- **Not in the data at all:**
  - 2012 signal plans;
  - bus occupancy or passenger loads (only daily boardings from 2007);
  - bus stop locations and dwell times;
  - the date the bus lane opened (all bus-lane sources are 2021);
  - hourly vehicle mix (only 16-hour totals extracted).

---

## 11. The data that would most improve the model

In order of value:

1. **Real road geometry** (OpenStreetMap download + lane check from satellite photos). This
   replaces the synthetic road.
2. **Current signal timing plans** for the Peace Avenue junctions (cycle, greens, offsets), from
   the UB traffic control centre.
3. **More travel-time runs**, or GPS/probe data (e.g. bus GPS, taxi or ride-hailing data), by
   direction and hour. Dozens of runs, not one or two, recorded to the second.
4. **Turning counts at more junctions**, especially Sapporo and the smaller junctions.
5. **Bus passenger loads** on Peace Avenue: on-board counts or smart-card data. This decides
   every break-even number.
6. **Bus stop positions, dwell times and route patterns** (where routes join and leave).
7. **Recent (post-2020) counts**, ideally with the existing bus lane in operation, and a
   violation share from cameras.

---

## 12. How to run it, step by step

You need Python 3 and SUMO: `pip install eclipse-sumo traci sumolib matplotlib`.

```bash
cd sim_v1_counts
bash run_everything.sh     # about 19 minutes on a 4-core machine
```

`run_everything.sh` deletes `output/`, `network/` and `demand/`, then runs these steps in order.

| Step | Script | What it does | Time |
|---|---|---|---|
| 1 | `scripts/data_inputs.py` | Reads every observed number from `../data/` by record id and checks each row is what we expect (location, date, direction). It stops with an error otherwise. Prints them and writes `inputs_used.csv` | seconds |
| 2 | `scripts/build_network.py` | Writes the synthetic road (points, road pieces, lane-to-lane connections) and calls SUMO's `netconvert`. It builds two networks: normal, and with the bus lane | seconds |
| 3 | `scripts/make_demand.py` | Turns counts + turning shares into individual vehicles with random arrival times, for seeds 1–5 and 101–102 | seconds |
| 4 | `scripts/calibrate.py` | Runs the 48 calibration simulations (4 at a time), scores each, writes `calibration_log.csv` and `calibrated.json` | ~8 min |
| 5 | `scripts/run_scenarios.py` | Runs scenarios A–E × seeds 1–5, plus a repeat of A seed 1 for the determinism check (26 runs) | ~11 min |
| 6 | `scripts/analyze.py` | Reads all outputs, runs the checks, writes the result tables, `verification.txt` and the two charts | seconds |

The terminal will show some SUMO warnings (e.g. emergency braking) and TraCI "Retrying"
messages for scenario C. These are normal.

**To change something:** edit `config.py`. Every setting is there with its source. Then rerun.
For example, to test 30% bus-lane violations, set `VIOLATION_SHARE` to `0.30`.

**To watch it:** run `sumo-gui -n network/open.net.xml -r demand/routes_seed1.rou.xml -a
demand/busstops.add.xml,output/scenarios/A_baseline_seed1/vtypes.add.xml,output/scenarios/A_baseline_seed1/signals.add.xml`.
This needs a computer with a screen.

---

## 13. Every file explained

| File / folder | What it is |
|---|---|
| `README.md` | This explanation |
| `config.py` | **All parameters**, each tagged `observed` (with record ids) or `ASSUMPTION` (with reason) |
| `run_everything.sh` | One command that rebuilds everything from scratch and prints the runtime |
| `inputs_used.csv` | Every data value read from `../data/`: record id, value, year, confidence, what it was used for |
| `calibration_log.csv` | All 24 calibration combinations, best first: speeds per seed, errors, TC-7 flows, GEH |
| `calibrated.json` | The chosen calibration and the observed targets |
| `scenario_plans.json` | The signal plan (cycle, greens, offset) for every junction in every scenario |
| `results_summary.csv` | **Main result.** Each measure × scenario: mean, SD, min, max over 5 seeds, % change vs A, and paired seed-by-seed difference vs A |
| `results_per_run.csv` | The same measures for each of the 26 runs |
| `person_delay.csv` | Delay per person for bus loads 10–100 |
| `break_even.csv` | Break-even bus occupancy per scenario, for car occupancy 1.2 / 1.5 / 2.0 |
| `verification.txt` | The automatic checks and their results |
| `calibration_chart.png` | Observed vs model speeds; GEH at TC-7 |
| `scenario_chart.png` | Car and bus whole-road trip times per scenario; delay per person vs bus load |
| `scripts/data_inputs.py` | Reads and checks the data (step 1) |
| `scripts/build_network.py` | Builds the synthetic road (step 2) |
| `scripts/make_demand.py` | Builds the traffic (step 3) |
| `scripts/simlib.py` | Shared code: signal plans, running SUMO, bus priority, reading results, GEH |
| `scripts/calibrate.py` | Calibration grid search (step 4) |
| `scripts/run_scenarios.py` | Scenario runs (step 5) |
| `scripts/analyze.py` | Tables, checks, charts (step 6) |
| `network/` | `corridor.nod.xml` (points), `open.edg.xml` / `buslane.edg.xml` (road pieces), `*.con.xml` (which lane may turn where), `open.net.xml` / `buslane.net.xml` (finished networks), `layout.json` |
| `demand/` | `routes_seedN.rou.xml` (every vehicle), `demand_seedN.csv` (same as a table), `busstops.add.xml`, `demand_summary.csv` |
| `output/` | Raw SUMO output, about 130 MB, **not saved in git** (regenerate with `run_everything.sh`). `output/calibration/<combination>_seed<N>/` and `output/scenarios/<scenario>_seed<N>/` contain `tripinfo.xml.gz` (scenarios only; one line per vehicle: departure, waiting to enter, trip time, time lost), `statistics.xml` (SUMO's totals), `tc7.xml` (virtual counter), `metrics.json` (our computed measures, including segment times taken from SUMO's per-vehicle route log, which is deleted after reading to save space), `plan.json` (signal plan), `tsp_stats.json` (scenario C: number of green extensions and early greens), the signal and vehicle-type files used, and `log.txt` (warnings) |
