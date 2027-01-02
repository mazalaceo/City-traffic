# The fourth jam: Peace Avenue / Chinggis Avenue / D.Sukhbaatar Street

**SOFTWARE TEST, no simulation here has passed an exam.** Nothing below was observed in Ulaanbaatar.
(`city/results/exam.txt` shows PASS for route times and junctions, but it does not test this jam or
this place.) No map, light or demand was changed, and nothing is proposed.

Marks: **VERIFIED** = read or measured in software by us. **ASSUMED** = our choice or our reading of
the evidence. **UNKNOWN** = not enough evidence.

## In short
In the three recorded jams, a car crossing the small junction from a slip road (a short side lane
for turning) stops in the **middle** of the junction. Southbound cars then meet it, stop inside the
junction too, and everybody waits for everybody (a **gridlock**), until SUMO lifts cars after 300 s.
The road between the two junctions is only 1.30 m long in our map, so a northbound car waiting at
the red light sticks back into the small junction. The slip car stops when such a car is there.

Grade by the rule fixed in [PLAN.md](PLAN.md): **SUGGESTIVE, not shown.** Mornings without a jam
also have such stops; there they end after 29 to 98 s. SUMO never directly told us that the
sticking-out car is what stops the slip car; we read that from positions.

## Review by the chief engineer (2 January 2027)
Checked again with separate code ([review_check.py](review_check.py)) and by reading the recordings: 112 of 4034 lifts, the same 10 mornings, the same three first cars, places and times. The grade stays **SUGGESTIVE**.
Four things the study did not connect:

1. **The stuck cars drive round the light.** VERIFIED: all three first cars come from the west on Peace Avenue, leave it by slip road `111527413`, cross the whole mouth of Chinggis Avenue and return to Peace Avenue by slip road
   `108195270`. Only 0 to 4 cars a morning do this; 458 to 565 go straight on at the light. It is possible in our map because OpenStreetMap lets both slip roads meet Chinggis Avenue in one point. Whether the street allows it: UNKNOWN.
2. **We had met this loop before.** It is place 12 of [junction_repair](../junction_repair/README.md) ("cars get stuck in the loop they form"), studied with the older trips that are not learned. There 670 of 1,703 west-to-east
   trips an hour of the city scenario (MODEL ESTIMATE) took the loop. Two separate studies now point at it. Banning only the mapped left turn there did not help (FAIL, 3 seeds).
3. **The light in our map is not the published one.** VERIFIED document: traffic control centre, annual report 2022, p. 42 (facts in `../../pilot/central_post/junction.py`): 4 phases, 140 s in the morning, both directions of Peace
   Avenue green TOGETHER. Our map, chosen by our tool: 5 green phases, one for the slip-road crossing and then each arm ALONE. The plan is from 2022; whether it still runs is UNKNOWN. Both city maps share this fault.
   What it does to this jam is UNKNOWN: it was not tested here.
4. **A left turn that should not exist.** Our map lets cars turn left from the west arm. The 2022 plan gives this turn no green, and OpenStreetMap carries a "no left turn" rule for this approach (relation 14107498).

**What follows.** Points 3 and 4 have evidence of their own, so they are candidates for a correction, whatever they do to the traffic. Point 1 has none: closing the loop because jams then vanish would be choosing by result, so the
loop stays until somebody who knows the street answers. **Answered the same day: impossible and illegal (LOCAL KNOWLEDGE), so the loop is a map fault too; see [`../close_turn/`](../close_turn/README.md).** Order: a written plan first, then a test on learned routes, after comparison 1 is judged. No map was changed.

## Words
- **BIG**: junction `cluster_1270396026_2513512815`, with a traffic light.
- **SMALL**: junction `1241686844`, south of BIG, no light.
- **Internal lane**: the path a car follows inside a junction.
- **Lift**: SUMO removes a car that stood 300 s.

## 1. The map
All tables: [evidence/map.md](evidence/map.md).

| Fact | Mark |
|---|---|
| OpenStreetMap puts the two junction points 29 m apart; in our map the road between them is 1.30 m in both directions, too short for one car (5 m, ASSUMED SUMO default) | VERIFIED |
| Other very short roads: 0.42 m (`1057499911`, east of BIG), 5.24 m slip road `108195270` | VERIFIED |
| BIG has one light shared with two signalled pedestrian crossings; 10 phases, actuated (green stretches from 7 to 50 s), so there is no fixed cycle | VERIFIED |
| That light never shows a "green, but give way" (`g`), so no left turn at the light has to find a gap | VERIFIED |
| SMALL has no light: turning cars from the slip roads must give way | VERIFIED |
| Northbound cars cross SMALL freely and then meet a red at BIG (green only in phase 8) with 1.30 m of room: "green at the first, not at the second" | VERIFIED |
| The light programme, lane turns, priority, junction shapes and the 1.30 m length come from our map-building tool and its settings (SMALL is on a "do not join" list) | VERIFIED file; the choice is OURS |
| OpenStreetMap: signals are tagged on BIG's two points and on the two crossings, not on SMALL; lane counts and some `turn:lanes` tags | MAPPED, not checked on the street |
| Whether a car may really drive from slip road `111527413` straight into slip road `108195270` (back onto Peace Avenue). We found no turn restriction for it | UNKNOWN when studied; since then LOCAL KNOWLEDGE: impossible and illegal |

## 2. How often (all 60 saved mornings)
VERIFIED from the logs; this matches the earlier rough count. A lift counts here if its lane ends at, or lies
inside, BIG or SMALL. Every lift with time, car, lane and reason: [evidence/lifts.csv](evidence/lifts.csv).

| Family | Mornings with a lift here | Lifts in each of those mornings |
|---|---:|---|
| D_s42 | 2 of 15 | 8, 10 |
| D_s7 | 0 of 15 | none |
| N_s42 | 3 of 15 | 1, 5, 8 |
| N_s7 | 5 of 15 | 6, 7, 21, 21, 25 |

112 of 4034 city lifts. It is all or nothing: 50 mornings have none, and one has 25.
Reasons in the log: yield 55, jam 51, wrong lane 6.

## 3. Six recordings
Bad: N_s7 `day_020`, `chance2000_19`, `chance2000_18` (25, 21, 21 lifts). Good (none here): N_s7
`chance1000_20`, `chance1000_19`, `chance1000_18`, each from the same day as its partner, another
random seed. All 6 replays repeated every city lift up to the stop time exactly (43 to 125 lifts
each), VERIFIED: [evidence/replays.json](evidence/replays.json). Numbers:
[evidence/windows.json](evidence/windows.json). Each window is 900 s.

**The first car to stand in the jam** (VERIFIED):

| Bad morning | Slip car | Stops in SMALL at, s | Cars with their back in SMALL from the north road, in lanes | First lift, s |
|---|---|---:|---|---:|
| day_020 | v21031 | 2617 | 0 and 1 | 2916 (this car) |
| chance2000_19 | v31983 | 2564 | 0 and 1 | 2863 (this car) |
| chance2000_18 | v31983 | 2699 | 0 (a second slip car, v86393, stops 13 s later) | 2998 (the first car) |

Note: by the plan's definition, the very first 100 s stop in `chance2000_18` is another car (v86593,
2542 s, 119 s in the east left-turn lane at a red light). It was not lifted. The gridlock starts later.

The car ahead was nobody: SUMO reports no leader. The light the slip car would meet next was red,
but it is 15 to 18 m ahead, and the slip road in between was empty (0 cars at every such stop).

**How it locks, example `day_020`** (positions VERIFIED, "because" is ASSUMED):
1. 2601 to 2610 s: two northbound cars wait at BIG's red, backs sticking into SMALL.
2. 2617 s: v21031 stops mid-junction, 14.6 m along its path.
3. 2633 to 2640 s: southbound cars arrive on green and stop in SMALL and on the 1.30 m road. One of
   them (v66872) wants the same slip exit as v21031. SUMO reports that v21031 waits for it.
4. 2646 s: the northbound cars leave. Nothing in SMALL moves anyway: they now block each other.
5. The northbound cars stop inside BIG. In the window 51 cars stand 20 s or more.

**Good mornings, same measures** (VERIFIED):

| Measure | 3 bad windows | 3 good windows |
|---|---:|---:|
| Share of the time before the jam with a car's back in SMALL (same seconds for each pair) | 32 to 49 % | 48 to 73 % |
| Times a slip car stood 5 s or more in SMALL / times a slip car crossed | 6 / 9 | 3 / 9 |
| ... of those, with a car's back in SMALL at that moment | 6 / 6 | 3 / 3 |
| Longest such stop, s | 300 (lifted) | 98, 0, 34 |
| Most cars standing 20 s or more at the place | 50 to 66 | 10 to 12 |
| Long stops (100 s or more) at the place | 72 to 93 | 0 |

So the sticking-out cars are **not enough**: good mornings have them as often or more. The same slip
cars (the demand is the same) also stop in good mornings. In `chance1000_20`, v21031 stops 17.0 m
along, with only lane 0 occupied behind it; southbound cars still get past and it leaves after 98 s.
At 14.6 m (lanes 0 and 1 both occupied, both bad cases) its body is further back, across the
southbound path. ASSUMED reading: a few metres and the timing decide. But `chance2000_18` locked
from 17.0 m too, with a second slip car, so position alone does not explain it.

## 4. The guesses from the plan
| Guess | Result |
|---|---|
| H1: cars stand inside a junction because the road is too short | Happens in all 6 windows. Part of the jam, not enough by itself (SUGGESTIVE) |
| H2: a queue on the 5.24 m slip road reaches back | Not seen at the start: that road was empty when the slip cars stopped |
| H3: a turning car finds no gap | Not as a plain wait for passing traffic: the first cars stand mid-junction among standing cars. Normal give-way queues still exist |
| H4: wrong lane | Not at the start of these three. The log gives it for 6 of 112 lifts |

## 5. What remains UNKNOWN
- Which car or rule inside SUMO stops the slip car. The recorder's questions ("car ahead?",
  "which crossing cars?") do not name a car that has already left the junction except for its back.
- How the other jammed mornings start. Only 3 of 10 were recorded, all N_s7. From the logs, a lift on
  the slip path `:1241686844_8_0` is also the first, or an early, lift in `D_s42/day_019` and
  `day_020`; the three N_s42 mornings, `N_s7/day_016` and `chance1000_17` have none on it.
- Why D_s7 never jams although 2 to 3 of its cars a morning make the same slip-to-slip trip.
- Only a few cars make these trips (routes per morning, over five days: slip to slip 0 to 4; slip to
  north 0 to 4). Whether real drivers do it at all, and what the real junction looks like.
- Anything about the real street. Three hand-picked bad and three good mornings are not a sample.
