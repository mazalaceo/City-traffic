# Learning routes over repeated days

Real drivers do not know the best way on the first morning. They try a way, remember how long it took, and
sometimes try another. This folder does the same with simulated drivers, using SUMO's car-by-car ("micro")
simulation every day. The faster "meso" mode is not used: in our test it picked the fastest way only about
half the time.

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

Needs SUMO 1.29 (`pip install eclipse-sumo traci`), numpy and numba. A settings file:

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
command then says plainly `converged` or `NOT converged`. Do not trust a result just because the trip time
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

## Does the learning settle? Not yet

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
