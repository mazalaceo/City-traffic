# working_v2: the working road map

This is a **second** road map for development. The benchmark map is never changed.
It is the benchmark's main roads, plus the main roads our download had missed, plus local streets,
plus traffic lights that the evidence confirms.

Words: **SUMO** is the car-by-car simulator. A **net** is its road map. An **edge** is one road piece
in one direction. A **gate** here means a quality check with PASS or FAIL.

## Build it (one command, about 6 minutes)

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
| `gates.py` | the quality checks (run by `build.py`; limits are provisional, ASSUMED) |
| `loadtest.py` | puts a random tenth of the trips on the map to find stuck places. A **software test**, not traffic results. |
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

## What is ASSUMED (not on the map)

- Lanes and speeds of added roads with no tag: 1 lane each way (2 on the motorway);
  motorway 80, trunk, primary and secondary 60, tertiary 50 km/h.
- The timing plan of every light (made by the converter, not copied from the city).
- A closed gate or bollard stops cars.
- Distances used for "same place" (all marked in the code).

## Known fault: do not run full traffic on this map yet

Joining small streets cut the main roads into scraps. Main-road pieces under 15 m: 1,896 (benchmark 295);
under 5 m: 731 (benchmark 130). Some are 0.1-0.2 m long and carry over 8,000 planned cars an hour. A scrap
like that locked the corridor pilot solid. The gate only reports it, so "all gates pass" does not mean
"ready to simulate". The trips are fine: all 87,841 kept, same departure times, every route can be driven.

## What this map cannot tell you

- Nothing here says how accurate the traffic simulation is. No pass mark was checked.
- Some short road pieces come from many small streets meeting main roads; queues there may look odd.
- The missing roads come from an older copy of OpenStreetMap than the download, so very new changes
  may not be in them.
