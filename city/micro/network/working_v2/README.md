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
| `merge.py` | before conversion: street ends a few metres apart on a main road become one junction |
| `cleanup.py` | after conversion: keep old junction shapes, join new scraps, add lane paths |
| `gates.py` | the quality checks (run by `build.py`; limits are provisional, ASSUMED) |
| `loadtest.py` | puts a random tenth of the trips on the map to find stuck places. A **software test**, not traffic results. |
| `control.py` | the same trips on the frozen map, and the teleport gate (see below) |
| `questions.py` | one list of questions for the owner, most important first |
| `lights.py`, `stable_ids.py`, `common.py` | shared code |

`asked_places.csv` holds a few questions written by hand after the turn study.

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
   before a short road. It clears most forced lane changes, but teleported more cars in the 30 % test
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

The code compares lift EVENTS; one car can be lifted twice. Counted as distinct cars the verdicts are the same: seed 42: 275 against a
limit of 256 (FAIL), seed 7: 346 against 397 (OK). Control: 205 and 318 distinct cars.

30 % of the trips (26,352 cars), teleport after 300 s. A "seed" is one random draw of trips and driving.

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

On the frozen ends the new map teleports 1.38 and 1.12 times as many cars as the control: one draw over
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
