# The individual-vehicle simulation: how it is built

Goal: every car in Ulaanbaatar simulated separately, so that queues appear because cars get in each
other's way. In the end you draw a road and watch how the traffic answers.

"Micro" is short for *microscopic simulation*: each car has its own position, speed and driver. We use
SUMO, a free simulator. The older model (`city/scripts/model.py`, called the *static model*) stays as it
is. It is fast and is used to choose which ideas are worth a slow vehicle simulation.

## Order of work
1. One or two real junctions with known lights. 2. The Bayanburd - Enebish - Ekh Nyalkhas corridor.
3. The whole city. 4. Drawing new roads on the vehicle simulation. We move on only when a stage passes.

## Folders
| Folder | What it does |
|---|---|
| `checks/` | Automatic tests. They look for wrong lights, overlapping cars, false gridlock, turns nobody can use, and lost cars |
| `pilot/` | Real junctions rebuilt from evidence, one folder each |
| `viewer/` | The page that shows the simulated cars |
| `learn/` | Repeated days: drivers remember yesterday and some choose another route |
| `network/` | Repairs of the city road map |

## Rules every part follows
- **The benchmark is never edited.** A repair writes a new file and says what it changed.
- **Four kinds of facts.** `VERIFIED` (with its source), `MAPPED` (from OpenStreetMap, not checked on the
  street), `REPORTED` (an official report says it for the city in general, not for this place) and `ASSUMED`
  (our choice). Nothing unknown is quietly filled in.
- **No fitting by cheating.** We never cut the number of trips or raise what a road can carry to make
  traffic look better.
- **A repair may not swap one fault for another.** Each repair runs before and after with the same trips,
  three random seeds, and all checks. (A *seed* fixes the simulator's dice, so a run can be repeated.)
- **Numerical limits are provisional** until the owner and the advisor have reviewed them.
- Never open or use `city/data/junction_counts.csv`, `data/traffic_counts.csv` or `city/private/`.
- Street-side facts older than two years carry their date: the city may have changed them since.

## The recording format (`ubtrace` version 1)
`pilot/` writes it and `viewer/` reads it. It is JSON, a plain-text data format. Distances are metres in
the junction's own map (x = east, y = north). Everything comes from the simulator's output files.

```
{ "format": "ubtrace", "version": 1,
  "meta": { "title", "place", "lat", "lon", "scenario", "seed", "step_s", "t0", "n_steps",
            "clock_start": "08:00", "sumo_version", "net_sha256", "trips_sha256",
            "facts": [ {"text", "status": "VERIFIED|MAPPED|REPORTED|ASSUMED", "source"} ],
            "result": { "scheduled", "entered", "finished", "waiting_outside", "teleports", "overlaps" } },
  "lanes":     [ {"id", "edge", "index", "width", "internal": bool, "shape": [[x,y],...]} ],
  "junctions": [ {"id", "shape": [[x,y],...]} ],
  "crossings": [ {"id", "width", "shape": [[x,y],...]} ],
  "links":     [ {"i": signal link number, "from": lane id, "to": lane id, "dir": "s|l|r|t|L|R",
                  "x", "y"} ],                       // x,y = where the stop line is
  "phases":    [ [step number, "GGrr..."], ... ],     // one row each time the lights change
  "vehicles":  [ {"id", "type", "length", "width", "from", "to", "start": first step number,
                  "x": [...], "y": [...],             // decimetres, whole numbers, FRONT bumper centre
                  "a": [...],                         // compass direction in degrees, 0 = north, clockwise
                  "v": [...],                         // speed in decimetres per second
                  "l": [...],                         // position in "lanes"
                  "s": [...] } ] }                    // SUMO signal bits: 1 right, 2 left, 8 brake
```
All six lists of a vehicle have one number per step, starting at `start`, with no gaps. If a car is taken off
the road (a *teleport*), it is split into two entries, `id` and `id#2`, and the second has `"after_teleport": true`.
