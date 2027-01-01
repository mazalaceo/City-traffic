# Small crossings of divided roads that the map cuts in two: results of steps 1-3

**SOFTWARE TEST. No simulation of single cars has taken an exam; nothing here is a forecast or a fact about a real street.**
Rules: [PLAN.md](PLAN.md). Step 4 (the whole city) has not been run.

Words: a **piece** is a stretch of road between two junctions. A **pair** is two junctions with a piece under 5 m between them, one
on each roadway of a divided road. A **lock** is cars standing for good, each waiting for another. An **overlap** is two cars'
outlines crossing each other, which cannot happen on a street.

## In short
- The list has **22 pairs**: 21 without a traffic light, 1 with (left alone).
- `room` (two junctions with space to wait) **could not be tested at places 2 or 6**. So nothing here says that `joined` and `room` agree.
- At places 2 and 6, `closed` had no lock in any of 5 seeds. `joined` (finished before) had none either.
- Drawing all pairs on the whole city map, which step 4 needs, **does not work yet** for `joined` or `closed` (below).

## Step 1: the list (`pairs.py`, [pairs.csv](pairs.csv))
| | pairs | planned cars over the piece (of 87,841 trips) |
|---|---|---|
| without a light | 21 | 2,585 |
| with a light | 1 | 402 |

No trip begins or ends on any of the pieces. No turn ban is mapped at any pair.

Is it really a street that crosses? (21 pairs without a light)

| evidence in the converter's input | pairs | planned cars |
|---|---|---|
| joined ways go on beyond both roadways | 4 | 845 |
| UNKNOWN: a street goes on beyond one roadway only | 10 | 1,018 |
| UNKNOWN: nothing goes on beyond either roadway (only a link between them) | 7 | 722 |

None is one single mapped way through both. In 4 of the 21 the piece is itself a main road, and 6 are link roads
(slip roads or short connections), so not every pair is a "small street".

Other pieces under 5 m, only counted (pairs of junctions):

| sort | count |
|---|---|
| small street to small street | 2,238 |
| one junction only is on a main road | 582 |
| end to end along a main road | 83 |
| both on main roads, but the roadways run the same way | 5 |
| both on main roads, but no roadway runs through | 3 |
| both on main roads, but a two-way road at one end | 2 |

The count depends on limits I had to choose (ASSUMED): 22 pairs for pieces under 5 m, 28 for under 8 m; 21 if slip roads
also counted as main roads.

## Step 2: the three drawings (`drawings.py`)
- `same`: the map sent through netconvert (SUMO's map builder) with nothing changed. The control.
- `joined`: the two junctions made one.
- `room`: each junction's outline drawn no wider than its own roadway. netconvert then decides how long the piece is.
- `closed`: the piece taken out; trips that used it are planned again.

Every drawing is compared with `same`; anything that differs away from the crossing stops the run.

### `room` needs two numbers, both at least 5 m
**Straight**: the free distance between the two roadway edges along the crossing, from mapped centre lines and lanes.
**Drawn**: the length netconvert gives the piece, from the outlines and the mapped path. It follows the bends, so the two can
differ a lot. A length could be typed in by hand; that was ruled out, because it would be invented.
The lane width of 3.2 m is ASSUMED, and so is the 5 m.

8 of 21 pairs pass. Pairs that pass, or where drawn is over 1.5 times straight (ASSUMED, flagged for a person to look at):

| pair (junction numbers) | place (lat, lon) | piece | planned cars | straight, m | drawn, m | room? | flagged |
|---|---|---|---|---|---|---|---|
| 1241686782 / 5862390146 | 47.90389, 106.9132 | secondary | 437 | 6.4 | 13.1 | yes | yes |
| 13808335505 / 13808335512 | 47.86949, 106.82542 | trunk link | 218 | 9.5 | 13.1 | yes | |
| 1653196904 / 4389070541 | 47.92314, 106.88868 | primary link | 131 | 9.1 | 11.7 | yes | |
| 3496206403 / 3496206405 | 47.90791, 106.95398 | residential | 75 | 9.5 | 10.7 | yes | |
| 1774294705 / 947443884 | 47.92242, 106.86697 | primary link | 66 | 9.2 | 18.2 | yes | yes |
| 13849622469 / 13849622474 | 47.92473, 106.89406 | primary link | 57 | 5.7 | 11.2 | yes | yes |
| 4397262490 / 9336413213 | 47.79128, 107.21722 | residential | 11 | 8.1 | 7.4 | yes | |
| 4397261983 / 4397262490 | 47.79115, 107.21736 | residential | 1 | 12.7 | 11.4 | yes | |
| 2084990965 / cluster_1000000015... | 47.93486, 106.90744 | residential | 177 | 3.4 | 15.2 | no | yes |
| 12431189241 / cluster_1159708092... | 47.90866, 106.80104 | trunk link | 137 | 3.7 | 22.1 | no | yes |
| 5852504644 / 5852504660 | 47.89021, 106.93206 | tertiary | 83 | 2.0 | 6.1 | no | yes |
| 4262016699 / 947444140 | 47.92422, 106.89232 | primary link | 32 | 4.6 | 7.5 | no | yes |

"Straight" is measured along the crossing. Measured at right angles to the roadways instead, 4397262490 / 9336413213 has
4.7 m and would not pass.

**Places 2 and 6 are "no room".** Place 2: straight -0.1 m (the mapped roadways touch), drawn 0.2 m. Place 6: straight 4.1 m,
drawn 3.9 m.

**The assumed width matters.** With 3.0 m lanes instead of 3.2 m (tried once, `pairs.csv` keeps 3.2 m):
place 6 would pass the straight test (5.0 m, exactly the limit) but still be "no room", because its two pieces are drawn 5.1
and 4.9 m. Place 2 stays far below. 9 pairs would have room instead of 8.

## Step 3: places 2 and 6, a quarter of the cars, seeds 42-46, one hour
`same` and `joined` are the finished runs of `../junction_repair/median.py`; `closed` is new (`step3.py`, [step3.csv](step3.csv)).
The same cars; with `closed`, 87 of 2,170 (place 2) and 78 of 3,899 (place 6) take another route. None is lost.

| place | drawing | seeds with a lock | first lock at that crossing | cars finished | mean trip, s | overlaps at the crossing | overlaps in the whole copy |
|---|---|---|---|---|---|---|---|
| 2 | same | 5 of 5 | 5 | 2,023-2,067 of 2,170 | 115-131 | 2-7 | 234-504 |
| 2 | joined | 0 of 5 | 0 | 2,098-2,103 | 102-103 | 0-1 | 243-286 |
| 2 | closed | 0 of 5 | 0 | 2,097-2,103 | 103-104 | 0 | 293-350 |
| 6 | same | 3 of 5 | 3 | 2,354-3,800 of 3,899 | 98-452 | 0-4 | 30-97 |
| 6 | joined | 0 of 5 | 0 | 3,787-3,799 | 97-98 | 0-3 | 74-88 |
| 6 | closed | 0 of 5 | 0 | 3,787-3,801 | 98-99 | 0 | 80-95 |

- Cars still waiting to get in at the end: none, except place 6 `same` (up to 550).
- No overlap that repeats between seeds appears at the crossing with `joined` or `closed`.
- `closed` removes the locks as `joined` does. That is no reason to choose it: it takes away turns that the street may really have.
- `room` was not tested at any place, so "`joined` and `room` agree" **cannot be claimed**.
- The overlap check still fails in **every run of every drawing**: most overlaps are elsewhere in the copies.

## Where the city's lifts are (`late_lifts.py`, building trips on v25p, SOFTWARE TEST)
| run | lifts | at the 22 crossings | at any junction with a piece under 5 m |
|---|---|---|---|
| everybody on the planned quickest route, seed 42 / 7 | 1,774 / 2,138 | 17 / 33 (1-2 %) | 515 / 620 (29 %) |
| after learning, mornings 16-20, seed 42 only | 267 (14-130 per morning) | **111 (42 %)** | 186 (70 %) |

So the test with planned routes hides these crossings: its lifts come mostly from everybody choosing the same roads. Step 4 was changed for that reason
(PLAN.md). Its first attempt was not valid: a plain rebuild of the city changes right of way at 58 turns. The second uses `patch.py`, which changes only the
crossings (`patch_report.txt`).

**Chance is large** (`chance.py`, `chance_N_s42.csv`): the same morning on the same map with another SUMO seed gave 24-393 lifts; over 15 such runs the mean is 111 and the
standard deviation 105.

## Checks that failed
| what | result |
|---|---|
| overlaps, all 30 runs | FAIL (see the table) |
| `same`, stuck cars / gridlock / slow strangling | place 2: 5, 2, 0 runs of 5. Place 6: 3, 1, 2 |
| finished `joined` map, place 6, "nothing else changes" | FAIL, small: the outline of the next junction (6236477546) and the line of a 0.2 m road there are drawn a little differently; lengths, speeds and turns are the same. Place 2: passes |
| whole city, `joined`, all pairs | netconvert **crashes** (segmentation fault). Three pairs each crash it alone: 12055261033/12055261038, 1241686782/5862390146, 5852504644/5852504660 (in each the piece is a main road). Leaving out `type="priority"` does not help |
| whole city, `joined`, the other 18 pairs | builds, every planned car can drive it, but FAILS "nothing else changes": two pairs share a junction, and making all three one also removes a 10 m trunk road (`1009872262~22`); the place 6 difference above is there too |
| whole city, `closed`, all 21 pairs | builds, nothing else changes, but **1 of 2,566** trips that used a piece has no way round (`v28706` uses the crossing at 47.79115, 107.21736 just after it starts; with all 21 pieces closed no route to its destination is found). The script stops |
| whole city, `room`, the 8 pairs with room | passes |
| small hand-made tests (`test_split.py`) | 7 passed |

No cars were simulated on the whole city.

## What went against the expectation
- The plan prefers `room` where the free length is known. At both test places there is no room.
- The plan assumes the piece gets its real free length from the drawing. netconvert draws along the mapped path, which often
  gives another length.
- `joined` was expected to work at every pair without a light. On the city map it crashes netconvert at three.
- Only 22 pairs, among about 2,900 pairs of junctions with a short piece. Step 4 would change 21 places. Whether that lowers
  the lifted cars noticeably is UNKNOWN until it is run.

## Unknown
- Whether each opening exists, who may cross or turn there, and whether a car can wait in the middle.
- Real roadway and lane widths.
- Full traffic, other places, the whole city, place 1.
- Why netconvert crashes on the three pairs.

## How to run
```
python3 pairs.py --net v25p/working.net.xml.gz --routes v25p/routes.rou.xml --trips v25p/trips.xml \
    --old-to-new v25p/old_to_new.json --osm v24/working.osm.xml --relations v25p/working_relations.json \
    --extract roads.json --changes v24/changes.csv --frozen bench60/net.xml.gz --out pairs.csv
python3 drawings.py --net PLACE/base/net.xml --pairs pairs.csv --only A:B --kind closed --cars PLACE/base/cars.xml \
    --out STEP3/PLACE/closed
python3 step3.py STEP3 MEDIAN_RUNS
python3 -m pytest -q test_split.py
```
`--osm` is the converter's input: it holds the small streets, and its point numbers are the junction names.
v25p was made from v24's input with only the speeds changed, so it has no input of its own.

## Whole city after learning, second attempt, seed 42 (`matched_N_s42.csv`; rule in PLAN.md; SOFTWARE TEST)
15 matched runs per map, same cars and routes. Sums over 15 runs, ratio to the untouched map, 90 % range.

| | untouched | joined | closed |
|---|---|---|---|
| lifts at the 16 crossings (limit 0.2) | 190 | 0: **MET** | 1: **MET** |
| lifts elsewhere (limit 1.25) | 1,477 | 1,864 = 1.26 (0.68-2.34): **cannot tell** | 1,448 = 0.98 (0.47-1.78): **cannot tell** |
| cars that do not finish (limit 1.0) | 2,329 | 3,060 = 1.31 (0.68-2.55): **cannot tell** | 1,943 = 0.83 (0.39-1.65): **cannot tell** |

So both drawings remove the lifts at the crossings themselves (11 % of all), and nothing shows that the city as a whole gets better: **neither is a candidate by the rule.**
Fixed routes: drivers did not learn again on the changed map. Seed 7 cannot turn this into a candidate, because both seeds are needed.

## The same test, seed 7 (`matched_N_s7.csv`)
| | untouched | joined | closed |
|---|---|---|---|
| lifts at the 16 crossings (limit 0.2) | 213 | 39 = 0.18 (0.00-0.62): **cannot tell** | 1 = 0.00 (0.00-0.01): **MET** |
| lifts elsewhere (limit 1.25) | 1,460 | 1,343 = 0.92 (0.55-1.63): **cannot tell** | 1,038 = 0.71 (0.56-0.96): **MET** |
| cars that do not finish (limit 1.0) | 1,583 | 1,842 = 1.16 (0.70-1.89): **cannot tell** | 1,140 = 0.72 (0.58-0.91): **MET** |

**Result by the rule: neither drawing is a candidate.** `closed` meets everything for seed 7 but not for seed 42, where one morning of five was much worse (1,088 unfinished cars against 346). Adding the two
seeds together now would be choosing the method after seeing the result. `closed` is worth a NEW test with new mornings, a rule written before it, and the tool in `../../compare`.
Even then flow alone does not decide: `closed` forbids turns across the middle of the road. If drivers really make these turns, that map is wrong, however well it flows. Photos or a visit settle that.
No simulation here has taken an exam.
