# Pilot junction: Central Post Office (Төв шуудангийн уулзвар)

Peace Avenue (Энх тайваны өргөн чөлөө) x D.Sukhbaatar street (north) / Chinggis Avenue (south),
47.91677, 106.91625. Every car is simulated separately with SUMO, a free traffic simulator.

**This simulation is NOT validated.** Nothing in it has been compared with observations of the street.
The numbers of cars are estimates from the city model, not counts. That city model has its own exam
result in `city/results/exam.txt`; read it before trusting any flow used here
(version 3: middle error 11 % on 10 hidden routes and 11 % on 6 junctions; the junctions are weaker evidence).
No car-by-car simulation of ours has taken an exam yet.

## Run it
    python3 run.py                            # seeds 42, 43, 44: results and check report in build/
    python3 run.py --ubtrace FILE             # also write the recording the viewer shows (08:00-08:15)
    python3 run.py --all-red 2                # variant: 2 s all red (the base has none)
    python3 run.py --smooth-lane-changes      # sliding lane changes (cars then overlap, see below)
    python3 -m pytest -q test_central_post.py # about half a minute
    python3 flows.py PATH/trips_100.rou.xml   # recount the turn flows from the city scenario

A *seed* fixes the simulator's dice, so a run can be repeated. Each run starts at 07:45 (warm-up) and
measures 08:00-09:00.

| File | What it is |
|---|---|
| `nodes.nod.xml`, `edges.edg.xml`, `connections.con.xml` | the road map, written by hand |
| `junction.py` | turns, light phases, crossings, driver settings, list of facts |
| `build.py` | makes the network and one light program for each of the five times of day |
| `flows.py`, `flows.json` | cars per hour for each turn (MODEL ESTIMATE) |
| `run.py` | simulates, records, measures, runs the automatic checks |
| `../pilot_*.py` | code shared with later junctions |

## Facts
VERIFIED = official document, REPORTED = a report says so in general (not checked for this junction),
MAPPED = OpenStreetMap (not checked on the street), ASSUMED = our choice.

| Fact | Status | Source or reason |
|---|---|---|
| 4 light phases, which turns are green in each | VERIFIED | Traffic Control Center annual report 2022, p. 42 (decision of 2022-05-05) |
| Phase lengths P1/P2/P3/P4 and cycle: 00-06 35/18/34/23=110; 06-10 53/17/46/24=140; 10-17 56/18/41/25=140; 17-22 57/18/39/26=140; 22-24 35/18/34/23=110 | VERIFIED | same |
| People walking: P1 north and south crossings 14+16 s, P3 west and east 20+10 s, P4 west 3+17 s | VERIFIED | same |
| No all red between phases | REPORTED | JICA 2022 p. 117, about the city in general; not checked here (see "All red") |
| Each phase ends with 3 s yellow | ASSUMED | not in the document |
| Cycle starts (P1) at 07:45 | ASSUMED | real position in the cycle unknown |
| Lanes at the stop line: west 4 (through, through, through, right), east 5 (left, left, through, through, right), south 4 (left, through, through, right), north 4 (left, through, through, right) | MAPPED | OpenStreetMap turn lanes; agrees with the plan drawing |
| Exit lanes: west 3, east 3, north 2, south 2 | MAPPED | OpenStreetMap |
| No left turn from the west, no U-turns | MAPPED / ASSUMED | no evidence for either |
| Where lanes are added along the arms | MAPPED | OpenStreetMap; which side of the road widens is ASSUMED |
| Lane widths 3.0-3.3 m, stop lines, crossing positions and sizes | ASSUMED | read roughly (about 1 m) from the 2022 overhead photo |
| Speed limit 60 km/h | MAPPED | OpenStreetMap |
| Cars per hour per turn | ASSUMED (model estimate) | counted from the city model's trips, `flows.json` |
| Arrivals are random (Poisson) | ASSUMED | no arrival data |
| Car 4.8 m x 1.8 m; acceleration 2.6, braking 4.5 m/s2; 1 s following time; 2.5 m gap; imperfection 0.5; speed spread `normc(1,0.1,0.2,2)` | ASSUMED | SUMO defaults, except size. To be replaced by filmed values |
| Drivers do not block the junction box | ASSUMED | SUMO default |
| A lane change takes one half-second step | ASSUMED | SUMO default, see "Lane changes" |
| Buses: off. `--bus-share` turns that share of Peace Avenue through cars into 12 m buses | ASSUMED | no bus data |

Arms are cut where the next signal is: west 260 m from the stop line (Baga Toiruu), east 220 m
(Ikh Surguuli / Olympic street), south 280 m (signalised crossing), north 360 m (none near).

## What the 2022 photo shows, against the map
- West 4 approach lanes and east 5: clearly visible, agree with the map.
- North: consistent with 4 in and 2 out, but the lane lines are too faint to prove it.
- **South: the queued cars form at least 5 columns where the map has 4 lanes.** Either drivers squeeze
  in an extra row or the map is wrong. Modelled as 4. Needs a video or a visit.
- East: cars are queued in the median-side (left turn) lanes, yet the model sends only 13 cars an hour
  left from the east.

## All red (rule written before the run)
*All red* = a moment when every light is red, so the junction can empty before the next green.

- **New base: 0 s.** JICA 2022 p. 117: "all red is not set for the signal phase. As a result, there is no
  time to remove vehicles from the intersection". This is **REPORTED**: a general statement about the
  city, not checked at this junction.
- The published phase lengths do not change, so the 2 s become green: green = phase length - 3 s yellow.
- **Variant:** `--all-red 2` (the old base, ASSUMED) stays available.
- Seeds 42, 43, 44. Reported for both: finished, waiting outside, longest queue, overlapping cars,
  and cars crossing the stop line on red (yellow beside it).
- If cars overlap in the junction because nothing clears it, that is reported as a fault. It is not cured
  by changing the all red, the demand or the drivers.

Measured afterwards (3 seeds, lowest - highest, 08:00-09:00). No overlaps appeared.

| | old: 2 s all red | new base: 0 s |
|---|---|---|
| finished | 7,281 - 7,380 | 7,404 - 7,500 |
| waiting outside at 09:00 | 544 - 588 | 428 - 471 |
| longest queue, cars: west / east / north / south | 60-65 / 52-54 / 164-166 / 54-64 | 59-65 / 50-52 / 160-172 / 54-64 |
| overlapping pairs (rectangle test / SUMO's list) | 0 / 0 | 0 / 0 |
| cars crossing the stop line on red / on yellow | 0 / 102-110 | 0 / 109-121 |

"0 on red" counts the light in force in the half second in which the car went over the line. SUMO's
default drivers do not run red lights, so this says nothing about real drivers. Without all red, SUMO's
cars still wait for a car that is in their way inside the junction, so no overlaps does **not** show that
a junction without all red is safe or smooth in reality.

## Results (MODEL ESTIMATE demand, 3 seeds, ranges)
Network and lights as in the table, 07:45-09:00.

| | lowest - highest of the 3 seeds |
|---|---|
| cars wanting to travel | 8,104 - 8,215 |
| entered / finished | 7,676 - 7,754 / 7,404 - 7,500 |
| still waiting outside the modelled road at 09:00 (almost all north) | 428 - 471 |
| teleports, overlapping cars, cars standing over 5 minutes | 0, 0, 0 |

Per turn, 08:00-09:00 (cars wanted / cars that crossed the stop line / mean delay of finished cars):

| Turn | wanted | crossed | delay s |
|---|---|---|---|
| west-east | 1,703 - 1,783 | 1,678 - 1,768 | 41 - 45 |
| east-west | 1,621 - 1,678 | 1,609 - 1,656 | 34 - 36 |
| east-north | 193 - 232 | 192 - 233 | 14 - 15 |
| east-south | 7 - 14 | 7 - 14 | 43 - 69 |
| south-north | 969 - 1,022 | 978 - 1,028 | 48 - 54 |
| south-west | 365 - 388 | 360 - 386 | 51 - 55 |
| **north-east** | 450 - 479 | **313 - 315** | **940 - 1,110** |
| **north-south** | 907 - 937 | **608 - 617** | **770 - 960** |
| north-west | 156 - 166 | 160 - 162 | 83 - 106 |

Longest queues (cars / metres back from the stop line): west 59-65 / 140-155, east 50-52 / 176-191,
north 160-172 / 350 (the whole modelled arm is full), south 54-64 / 177-228.

### The north arm does not fit
The model sends about 1,500 cars an hour from the north. P4 gives them 21 s of green in 140 s. By hand
(lanes x green share x 3600 / 2 s) that passes about 270 an hour turning left (wanted 461) and 540
straight (wanted 908). The simulation passed about 315 and 610. The queue grows for the whole hour.
Demand was **not** reduced. So the model's flows, the 2022 signal plan, or both are wrong for this arm.

### Sanity check of driver behaviour
Queued cars crossed the stop line 1.5 - 2 s apart (median per lane; means 1.6-2.7 s, apart from the
little-used east right-turn lane, 4.4-5.1 s). The textbook range is about 1.8-2.4 s. So SUMO's default
drivers are probably **too quick**, and real queues would be longer. A sanity check, not validation.

### Sensitivity: slower drivers (ASSUMED, off unless asked for)
`python3 run.py --driver-set textbook` changes one thing: the following time `tau` goes from 1.0 to
1.4 s, so queued cars cross about 2.0 s apart. Demand, lights and road are the same. It shows **how
much the answer depends on this one guess**. It is not a fix and not a better estimate.
Both columns below were run with the **old 2 s all red**; it has not been run again with 0 s.

| seeds 42 43 44, 08:00-09:00 | default | textbook (ASSUMED) |
|---|---|---|
| seconds per queued car, through lanes | 1.64 - 1.65 | 2.01 - 2.02 |
| entered / finished | 7,560-7,642 / 7,281-7,380 | 7,311-7,428 / 6,983-7,109 |
| waiting outside the model at 09:00 | 544 - 588 | 777 - 793 |
| of which north / east / south | 542-587 / 0-2 / 0-1 | 672-724 / 16-42 / 34-79 |
| longest queue, cars: west / east | 60-65 / 52-54 | 62-91 / 58-60 |
| longest queue, cars: north / south | 164-166 / 54-64 | 173-176 / 83 |
| mean delay of finished cars, s: west-east / east-west | 43-47 / 36-39 | 50-75 / 68-94 |
| mean delay, s: south-north / south-west | 51-60 / 56-61 | 160-224 / 161-217 |
| overlapping cars, teleports | 0, 0 | 0, 0 |

Queues and waiting grow a lot, mostly where demand is already close to what the lights can pass. So
the driver values must be filmed before queue lengths here mean anything.

## Lane changes
SUMO can draw a lane change as one step (default, used here) or as a 3 s slide. With the slide, cars
moved sideways into each other: about 150 overlapping pairs in one seed. SUMO's own collision report
does not see these; the rectangle test in `../../checks/overlaps.py` does, and the run then says FAIL.
`--smooth-lane-changes` turns the slide on if you want to look.

## Automatic checks (`../../checks`)
Traffic lights, accounting, overlaps, gridlock and stuck cars: PASS for all three seeds. Blocked turns:
INCONCLUSIVE, because east-north and east-south never build a lasting queue, so the rule cannot judge
them (the other 7 turns with traffic pass). West-south and south-east have no cars in the model.

## Things the city scenario does that this junction does not
- 9 trips an hour turn left from the west, which is not possible here. They are not simulated.
- It has no right turns at all from the west or the south.
- In the city network 670 of the 1,703 west-to-east trips an hour drive round through the two right-turn
  slip roads, never meeting the light. Here they go straight through the junction.

## What we do not know yet
- The signal plan since 2022, and whether police direct traffic here at rush hour.
- Real numbers of cars per turn, and how they arrive (in groups from the neighbouring lights or not).
- Driver behaviour: following time, lane changing, blocking the box.
- People walking: how many, and how long turning cars wait for them. **They are not simulated.**
- Buses and bus stops.
- The south arm's real number of lanes; whether U-turns are allowed.
- Right turn on red (not allowed here).

**Note of 1 January 2027 (entrance check, [audit/entry_check](../../audit/entry_check/README.md)).** "The north arm does not fit" holds for this small model only: 428-471 cars never got in, so it is not a measured limit of the street.
