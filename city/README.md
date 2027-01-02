# The city model: a guide for the owner

## What this is

This is a computer model of the morning rush hour (08:00-09:00) for the whole of Ulaanbaatar.
It was built so you can compare road projects: "What happens if we build this bridge, take a
lane for buses, or fix the signals?" You describe the project in a small text file. The model
runs the rush hour with and without it and shows how driving times and traffic change, and where
traffic moves to. Version 3 passed its exam (see the last section), so it describes today's rush
hour well. Use it to compare ideas and find promising ones, not to decide on its own.

## Watch the city

Open `view/index.html` in a web browser. Dots drive along the real roads for one rush hour, pale when
moving freely and red when jammed. Pick a project from the menu, switch to "What changes", or tap a road
to see its numbers. The dots follow the routes and speeds the model calculated; they are not live traffic.
To rebuild the page after the model or a project changes: `python3 city/scripts/export_view.py`.

## How it works

The top of `scripts/model.py` lists four questions. The model answers them in this order.

**1. How many car trips start in each neighbourhood?**
The city is cut into 150 neighbourhoods (called *zones*). Each zone gets trips in proportion to
the people living there. People far from the centre make fewer car trips, so the number drops
with distance from Sukhbaatar Square. *Everyday comparison:* counting how many people leave each
block of flats for work, with fewer leaving the blocks that are far from the bus and the roads.

**2. Where do they go?**
Trips prefer places that are near and attractive. Attractive means schools, hospitals, markets,
offices, shops and factories (counted from the OpenStreetMap map). This is called a *gravity*
rule. *Everyday comparison:* choosing where to have lunch. You pick somewhere close and popular,
not somewhere far and empty.

**3. Which way do they drive?**
Everybody takes the fastest route. *Everyday comparison:* a navigation app that sends each
driver the quickest way at that moment.

**4. How slow does each road get?**
The fuller a road is, the slower it is. Each road has a *capacity*: the number of cars per hour
that one lane can carry. Near capacity the road slows down a lot. The model uses a standard
formula for this (the "BPR formula", written at the top of `model.py`).
*Everyday comparison:* a corridor in a market. Ten people pass easily. A hundred people at once
and everybody shuffles.

**Steps 3 and 4 depend on each other.** If everybody picks the same fast road, it fills up and
gets slow, so some drivers switch to another road, which then gets slower, and so on. The model
repeats steps 3 and 4 until nobody can save time by changing route. That settled state is called
an *equilibrium* (traffic engineers say "user equilibrium"). *Everyday comparison:* the checkout
queues in a shop. People move to the shorter queue until all queues are about equally long and
nobody gains by moving. The model prints how far from settled it is as "numerical noise".

### Three more words you will meet

- **Calibration.** The model has unknown settings, such as how many trips there are and how fast
  roads really are at rush hour. Calibration means adjusting them until the model's driving times
  and junction counts match real measurements. *Comparison:* tasting a soup and adjusting the salt
  until it tastes right. Calibration is done by `scripts/calibrate.py`. It does not keep one "best"
  answer, because many settings fit almost equally well. It keeps **20** different ones
  (`data/settings.json`).
- **Held-out exam.** A model that was only adjusted to match data can look good just because it
  memorised that data. So some measurements are kept back: 10 driving routes and 6 junctions that
  tuning never sees (the 6 junctions were already used to judge versions 1 and 2, so the junction result is
  weaker evidence than the route result). The model is judged on those. *Comparison:* a school exam with questions you did not see
  in the homework. The pass marks were set before the first tuning run and are never loosened.
- **Induced demand.** When a road gets better, driving gets easier, so more people drive. The
  extra cars use up some of the gain. *Comparison:* a new, wide road makes people who used to take
  the bus try the car, until the road is crowded again.

## Test your own road idea, step by step

**1. Copy an example scenario.**

```bash
cp city/scenarios/example_new_bridge.json city/scenarios/my_idea.json
```

The examples in `city/scenarios/` are: a new bridge, a bus lane on Peace Avenue, better signals,
and 10 % fewer car trips.

**2. Get your coordinates.** Open OpenStreetMap or Google Maps, right-click the place and copy
the two numbers. The model wants them as `[latitude, longitude]`, in that order. Ulaanbaatar is
around 47.9 and 106.9.

**3. Edit the file.** This is a real scenario from the repository (the bridge):

```json
{
  "name": "EXAMPLE: new bridge over the railway, 2 lanes each way, Narny Road (at Khatanbaatar Magsarjav St) to Industrial Street",
  "changes": [
    {"type": "add_road", "points": [[47.9092, 106.8845], [47.9022, 106.8876]], "lanes": 2, "speed": 60}
  ]
}
```

- `name`: a title. It is printed at the top of the result and on the map.
- `changes`: a list. Each entry is one change. You can combine several.
- `type`: what kind of change. The kinds are listed below.
- `points`: the road, as a list of `[lat, lon]` points. The first and last must be within 0.4 km
  of a junction in the model. The model joins them to the nearest junction. Bends in the middle do
  **not** connect to roads they cross, like a bridge.
- `lanes`: lanes **per direction**.
- `speed`: the road's speed in km/h. This is its empty-road speed, the speed with no other traffic.

The change kinds (also described at the top of `test_road.py`):

| `type` | What it does | Extra fields |
|---|---|---|
| `add_road` | Builds a new road. | `points`, `lanes`, `speed`; optional `oneway`, `signals` |
| `lanes` | Adds or removes lanes on existing roads. A road with one lane cannot lose it. | `add` (e.g. -1), plus `road` and/or `box` |
| `capacity` | Multiplies how many cars the roads carry, e.g. better signals. | `factor` (e.g. 1.1), plus `road` and/or `box` |
| `close` | Closes roads. | `road` and/or `box` |
| `car_trips` | Changes the number of car trips in the whole city, e.g. 10 % switch to the bus. | `factor` (e.g. 0.9) |

How to pick roads: `road` is part of the street name **as written in `data/links.csv`**, which is
in Mongolian (Peace Avenue is `Энх тайв`). `box` is `[lat1, lon1, lat2, lon2]`, two opposite
corners of a rectangle. Use both together to narrow it down. Changes of kind `lanes`, `capacity`
and `close` need at least one of them, otherwise they would hit the whole city and the tool stops.

**4. Run with `--quick` first.**

```bash
python3 city/test_road.py city/scenarios/my_idea.json --quick
```

This tries only 3 settings. It checks that your file works and that the road names and
coordinates match something. **It is not a result.** Nothing is saved and the numbers must not
be used. If the tool says no road matches, fix the spelling or the box.

**5. Run the full test.**

```bash
python3 city/test_road.py city/scenarios/my_idea.json
```

It uses all 20 settings, so it takes much longer. It saves a text file and a map
(`city/results/my_idea.txt` and `my_idea.png`).

**6. Read the result.** The report shows:

- *today*: the average car trip in minutes, as a range.
- *soon* and *later* (see below): the change in average trip time in %, the change in total hours
  spent in traffic, and "better in N of 20 runs". **Minus means better.**
- *time saved for drivers*, in hours per rush hour.
- *car trips later*: how much driving changes.
- for a new road, how many cars use it.
- *Streets with the most relief* and *Streets that get worse*: where traffic shifts.
- *numerical noise*: effects smaller than this may be noise.
- at the end, the exam result, so nobody reads the answer without it.

On the map, blue means less driving time there, red means more, black is your project.

**Why a range over 20 settings?** We do not know the exact settings (how many trips, how fast the
roads really are). Many different sets fit the measurements about equally well. The tool runs your
project with each of the 20 and shows the middle value and the lowest and highest. If the range
crosses zero, for example from -2 % to +3 %, the model cannot say if the project helps. If "better
in 20 of 20 runs", the direction is robust, although the size is still uncertain.

**"Soon" versus "later".**
- *Soon*: the road opens, people choose new routes, but make the same trips as before.
- *Later*: driving became easier (or harder), so people change how much they drive. This is
  induced demand. The model assumes that if a trip gets 10 % faster, about 5 % more people make it
  (`ELASTICITY = 0.5` in `test_road.py`, ASSUMED). It then repeats until it settles.

Look at both. A project can look great "soon" and much weaker "later".

## Which file does what

| File | What it does |
|---|---|
| `test_road.py` | **The tool you use.** Runs a scenario file with and without the project, 20 times, and writes the result. |
| `scenarios/*.json` | Your project descriptions. Four examples are included. |
| `scripts/model.py` | The model itself: the road network, the four questions, the route search and the road-slowing formula. |
| `view/index.html` | **The moving map.** Built by `scripts/export_view.py` from `view/template.html`. |
| `scripts/calibrate.py` | Tunes the unknown settings and runs the exam. Needs the private driving-time files, see "Where the data comes from". **Do not run it casually**: running the exam changes the record (see `CLAUDE.md`). |
| `scripts/build_inputs.py` | Turns the raw map and the population map into the tables in `data/`. Only needed to rebuild them. |
| `scripts/osm_json_to_xml.py` | Converts the downloaded OpenStreetMap file into the format SUMO's `netconvert` reads. |
| `scripts/get_nso.py` | Downloads the National Statistics Office tables. |
| `data/links.csv`, `turns.csv` | The road pieces and which one leads into which. |
| `data/zones.csv` | The 150 neighbourhoods: people and how attractive each is. |
| `data/ub.net.xml.gz` | The road network as built from OpenStreetMap. |
| `data/junction_counts.csv` | Measured traffic at 16 junctions: 10 for tuning, 6 for the exam. |
| `data/exam3_routes.csv` | The start and end points of the 10 routes for the version 3 exam (not the measured times). |
| `data/nso_*.csv` | Statistics tables (population, vehicles). |
| `data/settings.json` | The 20 calibrated settings. **Never edit by hand.** |
| `results/exam.txt` | The exam result. The live verdict on how far to trust the model. |
| `tests/check_model.py` | Safety tests. Run `python3 city/tests/check_model.py`. |

## Where the data comes from, and its licence

| Data | Source | Licence / note |
|---|---|---|
| Roads and places (schools, hospitals, shops...) | OpenStreetMap | ODbL. Credit: **© OpenStreetMap contributors**. The result maps print it. |
| People per 100 m square | WorldPop, 2026 | CC BY 4.0 |
| Vehicles and population tables | Mongolian National Statistics Office (data.1212.mn) | Official statistics |
| Traffic counts at junctions and roadside stations | JICA reports (see `../data/sources.md`) | The PDFs are not stored here. Each number points to its page. |
| Rush-hour driving times | A map provider, through the Firecrawl service (the service does not name it; its signs point to Google Maps) | **Not in the repository.** The licence does not clearly allow publishing them, so they live in `city/private/`, which git ignores. |

Because of the last row, `calibrate.py` only runs where `city/private/` exists. **`test_road.py`
works without it**, because the tuned settings are already saved in `data/settings.json`.

## What it can and cannot do

**Can:**
- compare road projects fairly, side by side, with a range instead of one number;
- show where traffic shifts: which streets get relief and which get worse;
- include induced demand, the extra driving that easier roads bring.

**Cannot:**
- predict the exact number of cars or minutes on one street. Use it for city-wide and corridor-wide
  differences, not for one road piece;
- show queues that block the junction behind them. Every road piece is calculated alone, so queues
  never spill back. This can make a project look **better** than it is, because the model does not
  show the jams that block other roads;
- treat buses, walking, parking or small residential streets as separate things. Buses and
  walkers are not modelled, only cars. Parking is one flat time added to each measured route.
  Streets that are not in the model are replaced by a flat 20 km/h trip from the neighbourhood to
  the nearest main roads;
- show any time other than the morning rush hour (08:00-09:00).

**Many numbers are ASSUMED**, not measured. The main ones in the code:

- lane capacities per road type, for lanes with and without a signal at the end (`CAPACITY` in
  `model.py`). Calibration scales all of them together;
- the centre is "within 3 km of Sukhbaatar Square" (`CENTRE_KM`);
- side streets are driven at 20 km/h;
- roads with no speed limit on the map get 60 km/h, the limit on nearly every road that has one;
- three quarters of a zone's attraction come from mapped places and one quarter is spread by
  population, because shops and jobs that are not on the map exist everywhere;
- a quarter of the traffic runs the other way (home to work and back);
- how much each kind of place attracts trips (for example a university counts 40, a cafe 1) in
  `build_inputs.py`;
- the average car trip is 6.0 km (`TRIP_KM` in `calibrate.py`);
- the 0.5 response of driving to speed in `test_road.py`;
- the 8 "pizza slices" of the city, each with its own scaling of trips from home and to work.

## Exam status

The pass marks are fixed: median driving-time error at most 20 %, at least 8 of 10 routes inside
the measured typical range, and for junctions a median error at most 25 % with at least 4 of 6
within 35 %.

- **Version 1 failed.** Median driving-time error was 40 % (limit 20 %).
- **Version 2 failed narrowly.** Median error 23 %, 8 of 10 routes in range. The junctions
  passed with a median error of 10 %.
- **Version 3 passed.** Median driving-time error 11 %, all 10 routes in range; junctions 11 %, 5 of 6
  within 35 %. The routes were chosen before tuning and measured only after the settings were frozen.

What the pass does **not** prove:

- The exam checks today's traffic. Whether the model predicts the *change* after a project is untested.
  The best test would be a real road closure, measured before and after.
- Several exam routes start or end at the same places as tuning routes, so they are new trips but not
  entirely new parts of the city.
- Weak spots: Nisekh junction has half the real traffic, 100 Ail about 45 % too little, Sapporo and
  the West junction over 50 % too much. Be careful with projects next to them.

The live result is always in `results/exam.txt`, and `test_road.py` prints it under every
answer.
