# Streets and routes: checking tools

This folder checks the SUMO map and the trips. It changes no input file: every script writes **copies**
into a folder you choose with `--out`. (SUMO is the car-by-car traffic simulator; a "net" is its map file;
OpenStreetMap, "OSM", is the free public map we build it from.)

Words used:
- **turn-back**: a car drives along a main road and within 1 km is driving back along it.
- **zone**: one of the 150 neighbourhoods of the old model. **Trip**: one car going from zone to zone.
- **ASSUMED**: a number we chose ourselves, not measured. All of them are marked in the code.

## The tools

| Script | Question it answers |
|---|---|
| `turnbacks.py` | Why does each car turn back? Sorts every turn-back into a rule. |
| `missing_turns.py` | When a turn is missing: does OSM miss it too, or did our converter lose it? |
| `summary_shares.py` | How many turn-backs are believable, and how many come from our method? |
| `uturns.py` | Which U-turn links in the map are allowed, forbidden or unknown? Writes a fixed copy. |
| `local_streets.py` | Adds residential streets from OSM and lists places that need a look. |
| `trip_ends.py` | Starts and ends trips at buildings, keeping every zone-to-zone total. |
| `empty_road_gap.py` | On an empty road, where does a simulated car's time go? |

`roadnet.py`, `street_rules.py` and `tiny.py` hold shared code. The top of each file shows the full command.

## Run the tests

```
cd city/micro/network/streets
python3 -m pytest -q
```

The tests use tiny made-up streets, so they need no city data and finish in seconds
(some of them build a small SUMO map).

## Build the local streets, then the trips

These two need extra Python packages: `pip install pyarrow shapely numpy scipy` (and SUMO). If pyarrow is in a
separate folder, set `EXTRA_PYTHON_LIBS` to it (it is added after the normal packages).

```
python3 local_streets.py --main roads.json relations.json --overture FOLDER --out out
python3 trip_ends.py --net out/streets.net.xml.gz --bench-net BENCH/net.xml.gz \
    --trips BENCH/trips_100.rou.xml --buildings buildings.parquet --places places.json --out out
```

`FOLDER` holds street files from Overture Maps (open data made from OSM). `buildings.parquet` is a table
of building outlines. These are large downloads and are not stored in this repository.

`trip_ends.py` prints a **sum check**: the number of cars from every zone to every zone must be the same
as in the frozen scenario. If it cannot work out a car's zones it stops.

- A trip starts and ends at a building's "door": a point on the nearest street **of the same zone**.
- A car starting on a small street starts from standstill; on a main road it starts at normal speed.
- The report also says how far trip ends moved compared with the frozen scenario.

## Rules the street builder follows

- No private or closed streets, driveways or parking aisles. A closed gate or bollard cuts the street.
- A cut-off street is joined **only** if it really touches or crosses another at the same height
  (a bridge does not join the road under it). Near misses are written to `questions.csv`, not joined.
- A street that is missing from OSM is never drawn in. It goes on the question list.

## What these tools cannot tell you

- "Explained" means a rule fits the map and the model's times. Nobody has checked it on the street.
- The maps can be wrong or incomplete. Questions with coordinates need someone who knows the place.
- Buildings without a floor count, and all destination weights, are guesses (ASSUMED).
