# working_v2: the working road map

This is a **second** road map for development. The benchmark map is never changed.
It is the benchmark's main roads, plus the main roads our download had missed, plus local streets,
plus traffic lights that the evidence confirms.

Words: **SUMO** is the car-by-car simulator. A **net** is its road map. An **edge** is one road piece
in one direction. A **gate** here means a quality check with PASS or FAIL.

## Build it (one command, about 15 minutes)

```
export EXTRA_PYTHON_LIBS=FOLDER_WITH_PYARROW_AND_SHAPELY     # only if they are installed separately
python3 build.py --roads roads.json --relations relations.json --bench net.xml.gz \
    --trips trips_100.rou.xml --overture FOLDER --buildings buildings.parquet --places places.json \
    --evidence EVIDENCE_FOLDER --out DIR
```

The inputs are large downloads and are not stored in this repository.
Without `--evidence` no light is added.

## What you get in DIR

| file | what it is |
|---|---|
| `working.net.xml.gz` | the map |
| `changes.csv` | every change, with its source and reason |
| `shortcuts.csv` | side ways that planned routes really use because they are quicker |
| `forced_lane_changes.csv` | every new place where a car must change lane on a short road |
| `light_audit.csv` | each light: confirmed, added, or with no support |
| `old_road_changes.csv` | old roads that are now cut in pieces or changed |
| `old_to_new.json` | old road name -> new pieces (to compare with the old model) |
| `trips.xml`, `routes.rou.xml` | the frozen trips, moved to building doors, and a route for each |
| `report.json`, `gates.json` | the numbers and the gate results |

An old road keeps its name. If it is now cut, the pieces are `name`, `name~1`, `name~2` ...
To follow an old route on the new map use `stable_ids.translate`: not every old route can be followed.

## The other tools

| file | what it does |
|---|---|
| `diagnose.py` | why was a main road missing from the download? |
| `loops.py` | finds "leave and come back" loops in routes. `build.py` takes out those that are no quicker on an empty road; real shortcuts (slip lanes) stay. Run it again on any new route file. |
| `speeds.py` | the 60 km/h rule for roads with no limit on the map, and its quality gate |
| `speed_patch.py` | corrects only the speeds of a finished map, keeping its structure (see below) |
| `replan.py` | plans the same trips again on another map |
| `widen.py` | gives listed ways more lanes on a finished map (v25b) |
| `compare_maps.py` | every lane, junction and light difference between two builds, with its cause |
| `ramp_list.py` | the lanes ramp guessing added, and whether the map supports each place |
| `reported_lanes.csv` | lane counts taken from reports, used only with `--reported-lanes` |
| `merge.py` | before conversion: street ends a few metres apart on a main road become one junction |
| `cleanup.py` | after conversion: keep old junction shapes, join new scraps, add lane paths |
| `gates.py` | the quality checks (run by `build.py`; limits are provisional, ASSUMED) |
| `loadtest.py` | puts a random tenth of the trips on the map to find stuck places. A **software test**, not traffic results. |
| `control.py` | the same trips on the frozen map, and the teleport gate (see below) |
| `questions.py` | one list of questions for the owner, most important first |
| `lights.py`, `stable_ids.py`, `common.py` | shared code |

`asked_places.csv` holds a few questions written by hand after the turn study.

## Speeds

SUMO's converter gives a main road with no speed limit on the map 100 km/h (tertiary 80).  Up to v24 the
frozen map's roads kept that, which was wrong.  The city model's written rule is 60 (ASSUMED).  As written,
the rule covers `tertiary_link` but leaves primary, secondary and trunk **links at 80**.  Main roads that the
build ADDS keep their own documented speeds (motorway 80, primary and secondary 60, **tertiary 50**): the
two rules differ.

The map to work with is **v25p**: v24 with only the speeds corrected.  `bench60`, the control, is the frozen
map corrected the same way.  Roads, lanes, junctions, turns and the order of light stages stay as they were.

```
python3 speed_patch.py --net net.xml.gz --roads roads.json [--old-to-new old_to_new.json] --out NEW.net.xml.gz
python3 replan.py --net NEW.net.xml.gz --trips trips_100.rou.xml --out trips_100.rou.xml      # quickest routes
python3 replan.py --net NEW.net.xml.gz --trips trips.xml --out routes.rou.xml --like-build    # as build.py
```

- At six lights netconvert would also drop a separate left-turn stage at 60 km/h.  The patch does not: it
  only shortens their yellow and gives the seconds to the green before.
- v24 has four junctions shaped by hand in earlier steps that netconvert redraws on loading.  They keep
  their shapes and their old right of way; only their speeds change.

Gates of v25p and of v25b (2026-12-31): **13 PASS, 7 INFO, 1 FAIL**.  The FAIL is the known one: 298 forced lane
changes on short roads, the frozen map has 68.  "Every confirmed light" is INFO because v24's report was written
before the build counted the lights that could not be added.

**Building again from source with the new speeds is NOT USABLE yet** (the unfinished "v25").  The converter
guesses ramps from speed (79 km/h or more), so at 60 it guesses none, and at least one turn that the map
draws is lost (slip road 898538239 no longer joins the trunk road).  `compare_maps.py` lists the
differences.  `build.py` already writes the rule, so do not use a build made with it until the needed
ramps are named to the converter (`ramps.set`).

`ramp_list.py` lists the lanes ramp guessing added in v24 (compare the same conversion with guessing off):
95 places have a slip road or a merge / slight-turn tag on the map, 15 have nothing (2,285 lane metres).
None is changed.

## Lane counts from reports (v25b)

v25b is v25p plus 3 lanes each way on the Толгойт - Ард Аюуш road (REPORTED: six lanes, 25 m, 3.9 km,
open by 2025-10-31: ikon.mn/n/3j9z, times.mn/be5).

```
python3 widen.py --net v25p.net.xml.gz --lanes reported_lanes.csv --old-to-new old_to_new.json \
    --osm working.osm.xml --out v25b.net.xml.gz
```

The same turns stay; netconvert shares out the lane links again so that no new lane leads nowhere.  After
the split, and on the branch with a bridge (ways 1531887385-87), lane counts stay as they were: ASSUMED,
UNKNOWN (a ramp towards ГССҮТ was reported due between spring and July 2026; whether it is finished is
UNKNOWN).  Two crossroads on this road were to get lights (zindaa.mn/59y5, 2026-04-20) but the places are
not named: no light was added, they are UNKNOWN.

## Junction repairs (another folder) go on top

`../junction_repair/repair.py` rebuilds a net from its map file. Keep the whole build folder DIR where
it is: the net's settings name files in it (`working.osm.xml`, `bench_joins.nod.xml`).

```
cd ../junction_repair
python3 repair.py --bench DIR/raw.net.xml.gz --osm DIR/working.osm.xml --out REP/repaired.net.xml.gz
cd ../working_v2
mkdir NEW && cp DIR/working_relations.json NEW/          # the turn rules, which the gates read
python3 build.py ...same inputs as above... --start-from REP/repaired.net.xml.gz --out NEW
```

This was run on the default build.  The finished repaired net is **not** interchangeable with DIR:
799 of the 87,841 trips come out with another start or end road, and two pieces of one street (way
159140240) get other names.  So do not drive DIR's route files on it; use the ones in NEW.

## Turns over scraps without a new name

36 roads of the frozen map (480 m, nearly all shorter than 5 m) have no name in the new map: they became part of a
junction.  Turns to and from them cannot be compared by name.  The gate therefore drives **across** them: when the old
map led from road a over such scraps to road b, a car must still get from a to b within 60 m of new road
(`lost_across` in `gates.py`).  In v25p and v25b none of these drives is lost.  A scrap that cannot be tested this
way gives INCONCLUSIVE, not PASS.

## Tests

```
python3 -m pytest -q test_working.py
WORKING_V2_BUILD=DIR python3 -m pytest -q test_working.py      # also checks a finished city build
```

## Very short roads: how they are kept out

The converter cuts a main road wherever a street touches it. Two streets a few metres apart then leave a
scrap between them, and a scrap can lock a simulated road solid. The steps against this:

1. Street ends within 25 m of each other (or of a junction) on a main road are one junction. Never
   past another junction or over a bridge or tunnel. Near a traffic light the street is moved 25 m away.
2. Old junctions on a short main road keep the shape they have in the benchmark.
3. A new main-road piece under 5 m is taken into one junction (never two lights, never wider than 40 m).
4. Off unless asked (`--small-joins`): the same for small-street pieces under 5 m, but no junction on a
   main road is touched.  It took small-street scraps from 5,522 to 1,414, but did not reduce teleports in
   the load test, and 13 more junctions had a missing turn (76 instead of 63).
5. Off unless asked (`--lane-paths`): let a car drift into the lane it needs while crossing the junction
   before a short road. It clears most forced lane changes, but recorded more lift events in the historical 30 % test
   (2354 and 2481 with it, 1778 and 1586 without).

Gates: new main-road scraps PASS only because 7 pieces are **named exceptions**, each with its reason
(`NAMED_SCRAPS` in `gates.py`). The forced lane change gate **FAILS**: 298 movements, all listed in
`forced_lane_changes.csv`.

## What is ASSUMED (not on the map)

- Lanes and speeds of added roads with no tag: 1 lane each way (2 on the motorway);
  motorway 80, trunk, primary and secondary 60, tertiary 50 km/h.
- The timing plan of every light (made by the converter, not copied from the city). The 120 myangat light
  has our own simple plan: one green stage per direction, 30 s.
- A closed gate or bollard stops cars.
- A building's trips are spread over all street within 150 m of it, by street length.
- The distances above and every other limit (marked in the code).

## Known differences from the benchmark

- About 4.6 km of benchmark main road has one lane fewer: mostly the short extra ramp lanes the converter
  invents, which it no longer adds where a street now joins beside them.
- Not every old route can be followed on the new map.

## Load test (software test only)

```
python3 loadtest.py --net DIR/working.net.xml.gz --routes DIR/routes.rou.xml --out OUT --share 0.3
python3 loadtest.py ... --share 0.1 --teleport -1 --stuck       # nothing is lifted away; looks for locks
python3 control.py --test OUT --bench-net net.xml.gz --bench-trips trips_100.rou.xml --out CONTROL
```

**Teleport gate (PROVISIONAL, ASSUMED):** with 30 % of the trips the new map may not teleport more than
1.25 times as many cars as the frozen map with the same trips and quickest empty-road routes.

VERIFIED in `control.py` and `loadtest.py`. One car can be lifted twice. The gate compares distinct car IDs.
The two gate keys ending in `teleports` now count cars. The keys ending in `events` and the top-level
`teleports` count lifts. Place ranks and clusters use distinct cars, reasons count events. An event without
a known location still counts in the run. Only collision warnings count, excluding lift messages and totals.

Keep the sample XML, report, SUMO log and statistics together. The control checks IDs and departures,
replays the seed, duration, lift and collision settings (including recording mode), and checks coverage
including cars waiting outside. All selected cars must be due for comparison. Missing or inconsistent
evidence gives INCONCLUSIVE and a nonzero exit. Use separate output folders for the two runs.
The control refuses to overwrite the test log. New reports include a SHA-256 checksum, a short
value calculated from the sample file. A different value means the file changed. Older reports
cannot prove that a sample was unchanged. The router writes departures to milliseconds. These
runs start at zero with one-second steps. A check of a shorter run still needs every selected
departure to have become due.

**Results with corrected speeds (SOFTWARE TEST, 2026-12-31).** 30 % of the trips (26,352 cars), stuck cars lifted after 300 s.
Numbers are distinct cars lifted. A "seed" is one random draw of trips and driving.

| map and trips | seed 42 | seed 7 |
|---|---|---|
| **frozen map (bench60), empty-road routes: the control** | **48** | **71** |
| gate limit (1.25 x) | 60 | 88 |
| **the MAP itself:** v25p, trips start and end where the frozen ones do (corrected, see below) | 203 (FAIL) | 203 (FAIL) |
| v25p, trips from buildings | 1,474 (FAIL) | 1,754 (FAIL) |
| v25b (v25p with lane counts from reports), trips from buildings | 1,390 (FAIL) | 1,920 (FAIL) |

**Correction, 1 January 2027.** The third row used to say 160 and 152. In that test 350 of the 26,352 trips (1.3 %) started on a ramp piece that the new map does not have,
and the route finder silently let them drive only their last road. `control.py` now translates such pieces and stops with an error if a route does not start and end where
its trip does. That both seeds give 203 is a coincidence: different cars at different times, 12 cars in both. The other rows are not affected.

So v25p is **not accepted**, on both seeds. Correcting the speeds helped the frozen map a lot (205 -> 48) and the building trips little.
The reported lane counts (v25b) do not help clearly either: fewer cars lifted on one seed, more on the other.

**Why do building trips jam so much more?** Two diagnostics, each with its reading rule written before the run (seed 42 only: a direction, not
a proof). They are never models to use (`diagnostics/`).

| test on v25p, seed 42 | cars lifted | reading |
|---|---:|---|
| main-road trips | 203 (was 160) | start of the scale (0 %) |
| building trips, small-street part cut off at both ends (`trim.py`) | 1,432 | 97 % of the gap to 1,474 stays: joining from small streets is NOT the main cause |
| main-road trips plus 3,139 more cars, same total kilometres as the line above (`more.py`) | 421 (still with the 350 short trips) | 18 % of the gap to 1,432 (was 21 %): more driving alone explains only a part |

So most of it comes from WHERE the building trips drive: more cars want certain junctions, for example 47.92142, 106.90033 (2,317
against 1,561) and 47.92402, 106.96614 (1,691 against 1,190), and left turns at lights rise 26 % while main-road kilometres rise 10.5-12 %
(it depends on how distance is measured; where the extra distance comes from: `../detours/FINDINGS.md`).
The jams of the two sets are at different places. Which set is closer to the real city is UNKNOWN: both are ASSUMED. The number of trips and
the zone table were calibrated with trips that start on main roads, so with building ends they are no longer calibrated.
**That is an open decision, not something to repair by lowering demand.**

### Before the speed correction (historical)

VERIFIED as printed in the original README at `2d4da4d`, SOFTWARE TEST only. Seed 42 had 275 against a limit of 256
(FAIL), seed 7 had 346 against 397 (PASS). Control had 205 and 318 distinct cars.
The following historical table and ratios count **events**, including repeats.

30 % of the trips (26,352 cars), teleport after 300 s. A "seed" is one random draw of trips and driving.
**All numbers below were measured before the speed correction** (v24 and earlier maps, and the frozen map
with 100 / 80 km/h).  Do not use them; see the table above.

| map and trips | seed 42 | seed 7 |
|---|---|---|
| frozen map, its planned routes | 149 | not run |
| **frozen map, empty-road routes (the control)** | **213** | **337** |
| gate limit | 266 | 421 |
| **the MAP itself:** new map (default build), trips start and end where the frozen ones do | 294 (FAIL) | 379 (under the limit) |
| new map (default build), trips from building doors (*) | 1778 (FAIL) | 1586 (FAIL) |
| the same with `--small-joins` | 1855 (FAIL) | 2397 (FAIL) |
| test: building doors, each end moved to the nearest main road | 3570 | not run |

(*) Measured with the routes made on the `--lane-paths` version of the map: 75 (seed 42) and 73 (seed 7)
of the 26,352 routes are not the same as the default build's.

On the frozen ends the historical lift event ratios were 1.38 and 1.12 against the control, one draw over
the limit, one under.  So **the map itself does not pass yet**.  WHERE trips start and end matters far
more than the side streets themselves: with building-door places the count is about five to eight times
the control's.

## Two junctions where the queues start

With building-door trips, 33 % of the queue heads in a recorded 30 % run were at the first junction and
12 % at the second.  Neither has a light in either map.  Nothing was changed at them.

| | 47.92166, 106.81668 (`1477527671`) | 47.92156, 106.84668 (`cluster_13055593319_7983519700`) |
|---|---|---|
| known (MAPPED) | two primary roads cross: Толгойтын гудамж, 3 lanes each way, and Баянхошууны гудамж, 2 each way | a primary road (two one-way halves of 2 lanes) crosses Алтай-3 (tertiary, 1 lane each way) and a small unpaved street (1 lane, ASSUMED) |
| unknown | is there a light (a marker on a TCC map 11 m away leans yes; the 2022 report's two new lights on Толгойтын were not located); who gives way really; painted turn lanes | is there a light (no signal and no document found); who gives way really; painted turn lanes |
| who gives way in our map | Баянхошууны, to Толгойтын. **The converter chose:** no give-way, stop or signal tag, and both roads are primary | Алтай-3 and the small street, to the primary road. **The converter chose**, from the road classes in the map; no tag |

Cars in the hour, full scenario (all 87,841 trips, default build), against what each kind of control
could pass.  "Give-way" is the usual gap formula for one arm: first number with drivers accepting a 4 s
gap and following at 2.5 s, second with 5 s and 3.2 s (all ASSUMED); it is kind to the arm (any lane for
any turn) but assumes all the wanted main-road cars really pass.

| arm (lanes) | wanted (of them left) | gives way | give-way could pass |
|---|---|---|---|
| **first junction** | | | |
| from the west, Толгойтын (3) | 3029 (18) | left turn only | all / all |
| from the east, Толгойтын (3) | 2499 (322) | left turn only | 2280 / 1311 |
| from the north, Баянхошууны (2) | 1812 (1374) | yes | 78 / 26 |
| from the south, Баянхошууны (2) | 1369 (234) | yes | 83 / 26 |
| **second junction** | | | |
| from the west, primary (2) | 5076 (258) | left turn only | 3194 / 2904 |
| from the east, primary (2) | 1406 (58) | left turn only | 1050 / 407 |
| from the north, Алтай-3 (1) | 705 (516) | yes | 14 / 3 |
| from the south, Алтай-3 (1) | 1282 (1114) | yes | 12 / 3 |
| from the east, small street (1) | 27 (1) | yes | 22 / 6 |

A simple light (`../junction_load/capacity.py`: one green per group of turns that do not cross; 1,800 cars
an hour per lane, 120 s cycle, 4 s lost per phase, all ASSUMED).  "Load" above 1 means more cars want to
pass than can.  "Kindest": any lane for any turn, no time lost.  "Drawn": the map's lanes, with lost time.

| | first junction: load, cars an hour not served | second junction |
|---|---|---|
| default build, kindest / drawn (8,709 and 8,496 cars) | 1.08, 379 / 1.44, 1509 | 2.11, 3304 / 2.53, 3904 |
| frozen map, empty-road routes (7,603 and 6,555) | 0.92, 0 / 1.28, 561 | 1.60, 1630 / 1.84, 2110 |
| frozen map, its planned routes (6,149 and 3,636) | 0.76, 0 / 0.98, 0 | 0.73, 0 / 0.84, 0 |

So with empty-road routes neither a give-way junction nor a simple light can carry what is asked of the
second junction, on either map; only the planned routes of the frozen map fit under a light.  The trips
themselves are ASSUMED, not counted.

## What this map cannot tell you

- Nothing here says how accurate the traffic simulation is. No pass mark was checked.
- The missing roads come from an older copy of OpenStreetMap than the download, so very new changes
  may not be in them.


## Reading the build checks

VERIFIED in `gates.py` and `build.py`. The connected length share is tested before rounding.
The turn check retries shorter paths within the same 60 m allowance. Missing road translations are
listed separately and block a pass. Trip checks need positive, matching XML and report counts,
known endpoints and the explicit start speeds written by the trip builder. Zone checks also need
the start and end zone IDs. The file must contain individual trips without a mixture of routed
vehicles or flows. A flow describes a series of vehicles. An increase in distinct starts must match
the count of different starting roads in the XML. A recorded fault still fails.
A missing unsupported-light count or incomplete trip evidence gives INCONCLUSIVE, which stops a
clean exit. An optional confirmed-light audit without a count gives INFO. An audit with confirmed entries now
writes a zero explicitly when it found no missing lights.

**Note of 1 January 2027 (entrance check, [audit/entry_check](../../audit/entry_check/README.md)).** "Joining from small streets is NOT the main cause" rests on one seed and a change that also moved starts and ends. Read it as an observation, not as an exclusion.
