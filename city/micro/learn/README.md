# Learning routes over repeated days

ASSUMED driver behaviour. Drivers try a route, remember how long it took, and sometimes
try another. VERIFIED in `simulate.py`. This software uses SUMO's car-by-car simulation every day.
Every result here is a SOFTWARE TEST. No simulation has passed an exam.

## One picture

```
   drivers: each has a start road, an end road, a fixed departure time and up to 5 remembered routes
        |
        v
  +---> MORNING    SUMO drives everybody, each on today's chosen route
  |       |        (optional: a stated share of drivers may change route on the way)
  |       v
  |     EVENING    how long did each road take, in every 5-minute slice?   (all cars, also stuck ones)
  |       |        mix with yesterday's belief. Each driver knows their own trip time exactly.
  |       v
  |     NIGHT      a share of drivers think again (50% after day 1, then 25%, 17% ... never below 10%):
  |       |          look for a new best route  ->  compare with remembered ones
  |       |          switch only if it saves more than 5% and more than 10 seconds
  |       v
  +---- NEXT DAY   unless few drivers could still save meaningful time: then stop
```

Words used here:
- *belief*: the travel time of each road that drivers expect, built from earlier mornings.
- *relative gap*: of all driving time, the part that could be saved if every driver took the best route at the
  believed times. 0 means nobody can do better.
- *can save*: share of drivers who could save over 5% and over 10 seconds. Beside it: the share of all driving
  minutes those drivers account for (`can_save_minutes_share`) and the middle one of their possible savings in
  seconds (`can_save_median_s`).
- *teleport*: SUMO lifts a car that has not moved for 300 s further along its route. It is a sign of gridlock,
  not a repair; we count it.
- *seed*: a number that fixes the simulator's dice, so a run can be repeated exactly.

## How to run

VERIFIED in the learner and tests. Use SUMO 1.29, TraCI, NumPy and Numba. A settings file follows.

```json
{"net": "roads.net.xml.gz", "trips": "trips.rou.xml", "days": 30}
```

```
python city/micro/learn/run.py settings.json --out run1        # run (or continue) the daily loop
python city/micro/learn/run.py --report run1 run2 run3         # compare runs, e.g. three seeds
python city/micro/learn/run.py changed.json --out run2 --warm-start run1   # changed map, same drivers' memory
python -m pytest city/micro/learn/tests -q                     # the tests (about half a minute)
```

`--warm-start` is how you try a new or closed road: the drivers keep what they learned, forget routes that can
no longer be driven, and find the new road over the following days.

A run can only be continued on the very same map file: if the map changed (speeds, lights, anything), use a
new `--out` folder.

In `run1/` you find `config.json` (every setting used), `days.jsonl` (one line of numbers per day),
`state.npz` (the drivers' memory, so a stopped run continues from the last finished day) and the raw SUMO
files of the latest day only.

## Continuing a run and comparing seeds

VERIFIED in `learning.py` and `run.py`. A *checkpoint* is the complete memory after a finished
morning. The program writes a temporary file and replaces the old checkpoint in one operation.
Repeat the same command with the same inputs after a stop. If SUMO was partway through a morning,
the learner discards that attempt and drives the whole morning again with the same seed.
It rebuilds `days.jsonl` from the checkpoint and finishes removing old raw days according to
`keep_raw_days` even if the run already reached its limit.
Keep input files unchanged, including any warm start needed to repeat day one. Use one writer
per output folder. Run time can differ.

VERIFIED in `run.py`. An *arm* is a set of runs with the same settings apart from seed,
day limit and raw file retention. Give arms names to keep experiments separate.

```
python city/micro/learn/run.py --report base=base1 base=base2 change=change1 change=change2
```

With plain folder arguments the command groups matching settings and uses the first folder name.
When names collide it shows the paths. An existing path containing `=` is treated as a folder.
It cannot tell if different warm starts or changed file contents hide behind the same settings.
Use explicit names for those. Each row shows the smallest and largest last-day values across
the listed runs. A single number means the endpoints agree. Check the day range and seeds before
comparing. On road and outside count unfinished trips. A star marks a trip-time range containing
a lower bound. The final column counts runs whose saved flag and consecutive daily shares both
satisfy the recorded stop rule. Only an entire row passing gets the positive label. Missing rule
settings or gaps in the day sequence from day one give an unknown result. Repeating a folder
counts it again. The displayed seed list lets you spot repeats.

## Testing on a host without local sockets

VERIFIED in `tests/inprocess.py` and `tests/sumo_calls.cpp`. TraCI normally sends commands
to SUMO over a local connection called a socket. If the host blocks sockets, the commands
below run the same pytest suite with SUMO's installed C++ library instead. From this folder
use the installed SUMO package directory as `S`. No installation is needed. The small helper
translates only the calls used by the tiny maps, whose IDs have no spaces. It sends them to
the simulator in the Python process. It does not test the socket connection. Other mornings
still use the normal SUMO executable. The helper is never loaded by the learner.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
mkdir -p .review
g++ -std=c++17 -shared -fPIC -I"$S/include" tests/sumo_calls.cpp -L"$S/lib64" -lsumocpp -o .review/calls.so
LD_LIBRARY_PATH=$S/../sumo_data/.libs:$S/lib64 python tests/inprocess.py .review/calls.so -q tests
```

VERIFIED in `tests/test_restart.py`. One test leaves partial files from a shortened run.
Another interrupts the live simulator after a step, before closing, with rerouting active.
Both start again from the preceding checkpoint. The tests also cover the short gap between
replacing a checkpoint and updating the day log.

## Profiling a SOFTWARE TEST

ASSUMED sampling plan for the unaccepted v24 map. Set `V24` to its directory. From this folder,
use one thread and one process at a time. Use a fresh output directory and a fresh Numba cache
for each cold run. Numba translates the route search to machine code and can reuse that work.

```
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
mkdir .measure
python tests/profile_run.py "$V24" .measure --sample
NUMBA_CACHE_DIR=$PWD/.measure/cache timeout 1190 python tests/profile_run.py "$V24" .measure/run
```

VERIFIED in `tests/profile_run.py`. The helper expects inline vehicle routes. It keeps every
19th vehicle starting with the first, in file order. It runs a single morning with default
settings and all sampled drivers. Startup includes imports and initial plans. Day time includes
saving. Timers inside other timers overlap. CPU seconds measure work in Python's process and
exclude the separate simulator. Add `--replay .measure/run/day_001` with a new output folder
to measure the learner alone using the recorded files. Replay requires byte-identical plans.
Use the same network and settings. A replay cannot test SUMO.

VERIFIED in `tests/test_exact.py`. The fingerprint is a SHA-256 checksum of daily summaries
except `sumo_s` and `total_s`, each morning's route file and the final memory arrays, including
tomorrow's choices. A changed bit should change the checksum. Compare against the original
program with the same inputs, seed, SUMO 1.29 and Python environment.
For two live one-day folders, use `python tests/check_profile.py OLD NEW` to compare the
actual data including checkpoint metadata (the saved counters and daily history), edge
measurements and interval times. This check also requires smaller edge output.

## What saves work

VERIFIED in `roadgraph.py`, `paths.py`, `learning.py` and `simulate.py`.

- The XML readers handle road data as it arrives. The map reader stores shapes only for ordinary
  roads. The daily reader puts each measurement straight into the time table. SUMO still measures
  internal edges. Only sampled seconds, speed, exits, arrivals and waiting time go into `edges.xml`
  alongside identifiers and interval times. Other raw edge statistics are no longer available.
- A fresh start needs only one copy of empty-road times for search. Warm starts keep every slice.
  The A* route search explores promising roads first. A *heap* is its waiting list with the
  cheapest road at the top. The search reuses arrays for that list and keeps each road's search
  data together. Equal costs still favour the lower road number. Calculations keep their order.
- The checkpoint uses faster lossless compression. It can take more space. The arrays and file
  format remain readable with NumPy.

VERIFIED defaults from SUMO 1.29 `sumo --save-template -`. The simulation step is one second,
simulation threads default to one and mesoscopic mode is off. The learner leaves all three alone.
ASSUMED risks for exact comparisons follow. Changing step length changes when vehicles can react
and how their motion is calculated. More threads can change the order of work and random draws.
Reproducibility with a fixed thread setup does not guarantee agreement with one thread.
Mesoscopic mode moves vehicles through road segments with a different queue model. None of
these alternatives is assumed to give identical results.

## The files

| File | What it does |
|---|---|
| `roadgraph.py` | reads the SUMO map: roads, legal turns, turnarounds, opposite directions |
| `paths.py` | fast route search at times that change over the morning; personal taste |
| `simulate.py` | writes the day's demand, runs SUMO, reads the results |
| `reroute.py` | limited route changes during a trip |
| `learning.py` | the daily loop and all settings |
| `run.py` | the command line |

## Rules the code keeps
- **The same trips every day. No trip is dropped.** A car that did not finish, or never got onto the road,
  stays in the accounts; its time counts as the time so far and the day is marked "lower bound". A driver with
  no possible route stops the run with an error.
- **A jammed road never looks fast.** Road times come from the speed of every car on the road, finished or not.
  If cars stood there and none got out during a whole slice, a car driving on then is charged that slice too.
  A car's own unfinished trip costs the time so far plus the believed time for the rest.
- **Route changes on the way** (`reroute_share`, 0 unless you ask): only that share of drivers (the same people
  every day), at most `reroute_max_per_trip` times, only for a saving above both limits, never by a
  turnaround, and never back along a street driven in the last 1000 m. We enforce this ourselves through TraCI
  (SUMO's remote control), because SUMO's own rerouting device has no "at most N times". Every change is
  written to `reroutes.jsonl`.
- **Departure times are fixed.** `departure_time()` in `learning.py` is the place for departure-time choice.

## Choice rule
The default is "switch only if it saves more than x%" (`threshold`). Reasons: it can come to rest (when
nobody can save that much, nobody moves), the same numbers are the stop rule, and a survey can ask a driver
"how much faster must the other way be before you change?". `"choice_rule": "logit"` is also available: there
drivers pick each route with a chance that falls with its time, so some keep moving even at rest.

## Dice
By default SUMO gets a different seed every day (`seed*1000 + day`), so drivers do not learn one lucky
morning. Set `new_seed_each_day` to false to repeat the same dice. To see how much of a result is chance,
run the whole thing with several `seed` values and use `--report`.

## When does it stop?
When *can save* is under 5% on 3 days in a row (and at least 8 days have passed), or at the day limit. The
command gives a positive label only when the stop rule passes. Do not trust a result just because the trip time
stopped moving: in one of our tiny tests (an added link) the numbers looked like a lasting paradox on day 10
and were gone by day 40.

## Settings we ASSUMED, and what observation could set each

| Setting (default) | What it means | What could set it |
|---|---|---|
| `min_saving_share` (0.05), `min_saving_s` (10) | how much faster another way must be | ask drivers; GPS traces of the same trip on many days |
| `learn_weight` (0.5) | weight of today against memory | route shares counted day by day after a closure or new road |
| `reconsider_first` (0.5), `reconsider_min` (0.1) | share who think again each night | GPS traces: how often a regular trip changes route; the same before/after data |
| `route_set_max` (5) | routes remembered | GPS traces: different routes used per regular trip in a month |
| `taste_spread` (0.05) | liking or disliking roads for personal reasons | GPS traces: different routes chosen for equal times |
| `logit_theta_s` (60) | only for the logit rule | GPS route-choice data |
| `uturn_penalty_s` (30) | dislike of turning around | video at turnaround places |
| `reroute_share` (0) | drivers who change on the way | survey of navigation-app use |
| `reroute_max_per_trip` (1), `reroute_period_s` (300) | how often they change and look | survey; app behaviour |
| `reroute_min_saving_share` (0.1), `reroute_min_saving_s` (60) | how big a saving makes them turn off | survey; app behaviour |
| `reroute_no_turnback_m` (1000) | no driving back along a street this recent | counted turn-backs on video or GPS |
| `slice_s` (300) | time step of the travel-time memory | technical: try 120 and 600 |
| `min_speed_ms` (0.1) | slowest speed used for a road | technical: try other values |
| `time_to_teleport_s` (300) | same as the benchmark runs | technical: -1 shows gridlock as it is |
| `end_s` (last departure + 1800) | end of each morning | technical: long enough for cars to finish |
| `stop_share` (0.05), `stop_days` (3), `min_days` (8) | stop rule | provisional, for the owner and advisor to review |

Fixed in the code, also ASSUMED: opposite directions of a street are within 80 m (`roadgraph.py`); a car
closer than 50 m to a junction decides from the next road (`reroute.py`).

## Limits
- Drivers only choose routes, not departure time, car or bus.
- Believed road times are averages per slice; one driver's luck with a light differs from the average.
- The route search treats times as fixed within a slice, so it is very slightly approximate.
- Waiting outside the map (before the car can get onto its first road) is counted in trip times but not in
  route choice, because every route of a driver starts on the same road.
- A result is only as good as the map and signals under it. Runs on maps with known junction faults are
  software tests, not statements about traffic in Ulaanbaatar.

## Earlier observations

VERIFIED as historical notes in this README at revision `308e126`. These SOFTWARE TEST results
were recorded there. Their original output and the suggested causes are unverified in this review.

On a medium test area (a software test: one seed, no traffic claim) it had not settled after 30 mornings.
Ten more mornings were then run from the same state, changing one thing at a time. Mean of the last 5:

| Changed | can save | gap | teleports per morning |
|---|---|---|---|
| nothing | 0.173 | 0.126 | 12-239 |
| same dice every morning | 0.138 | 0.055 | 13-160 |
| belief = plain average of all mornings | 0.129 | 0.057 | 9-122 |
| 30 % of drivers reconsider instead of 10 % | 0.098 | 0.025 | 12-52 |

- With routes frozen, 72 % of the teleports happen at two junctions the city map draws wrongly or without its
  light: Peace Avenue x Chingis Avenue (split into two) and Enebish x Ekh Nyalkhas. Repair the map first.
- No default was changed. The stop rule (5 % / 10 s) is under review; one driver's time varies more than that.

## Review checks planned before rerunning

ASSUMED pass rule for this SOFTWARE TEST. Compare revision `308e126` with the reviewed learner.
Expect exact route files, all daily fields except `sumo_s` and `total_s`, and every saved array
including tomorrow's choices. Require equality on the three tiny seeds and on one live v24
morning with seed 42 and every 19th vehicle from index zero. Require the same five edge fields
and intervals in order, with smaller edge XML. Expect lower startup and daily CPU seconds in
fresh processes with empty Numba caches. Record elapsed time too. No prediction of SUMO speed.
Expect the same results after interruption, including reroutes. Require the report to show
ranges within each arm and only award a positive label when all seeds pass the full rule.
Expect all learner tests to pass. Record any failures and test transport limitations.

ASSUMED follow-up. Expect each offline replay to produce the live run's exact fingerprint and
both live runs to agree. Compare process CPU seconds again, expecting lower startup and daily
CPU for the reviewed code. Keep the live measurements separate. Elapsed times include waiting
on a shared host. These tests cannot isolate the cause of time spent waiting.
