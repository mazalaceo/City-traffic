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

`../junction_repair/repair.py` rebuilds a net from its map file. Give it `DIR/raw.net.xml.gz` and
`DIR/working.osm.xml`, then run `build.py` again with `--start-from repaired.net.xml.gz`.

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
4. The same for small-street pieces under 5 m, but no junction on a main road is touched.
   `--no-small-joins` skips it. It takes small-street scraps from 5,522 to 1,414, but it has not reduced
   teleports in the load test, and 10 more junctions have a missing turn (76 instead of 66).
5. Off unless asked (`--lane-paths`): let a car drift into the lane it needs while crossing the junction
   before a short road. It clears most forced lane changes, but teleported more cars in the 30 % test
   (2354 and 2481 with it, 1778 and 1586 without).

Gates: new main-road scraps PASS only because 7 pieces are **named exceptions**, each with its reason
(`NAMED_SCRAPS` in `gates.py`). The forced lane change gate **FAILS**: 294 movements, all listed in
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

30 % of the trips (26,352 cars), teleport after 300 s. A "seed" is one random draw of trips and driving.

| map and trips | seed 42 | seed 7 |
|---|---|---|
| frozen map, its planned routes | 149 | not run |
| **frozen map, empty-road routes (the control)** | **213** | **337** |
| gate limit | 266 | 421 |
| new map without lane paths or small joins | 1778 (FAIL) | 1586 (FAIL) |
| new map as built now (with small joins) | 1855 (FAIL) | 2397 (FAIL) |
| test: new map, trips start and end where the frozen ones do | 294 | not run |
| test: building doors, each end moved to the nearest main road | 3570 | not run |

The last two rows: WHERE trips start and end matters far more than the side streets themselves.  The
frozen ends give almost the control's result on the new map; the building-door places do not, with or
without side streets.

## What this map cannot tell you

- Nothing here says how accurate the traffic simulation is. No pass mark was checked.
- The missing roads come from an older copy of OpenStreetMap than the download, so very new changes
  may not be in them.
