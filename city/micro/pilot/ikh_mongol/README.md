# Pilot junction 2: Ikh Mongol (Их Монгол уулзвар)

Ikh Mongol Uls street x Niislel Khuree avenue, 47.89984 N, 106.93080 E. A *slip road* is a separate
short lane for right turns that goes round the traffic light.

**This simulation is NOT validated against real observations.** Car numbers are model estimates and
the road layout comes from a map that nobody has checked on the street. The city model's exam result
is in `../../../results/exam.txt`.

## Run it
    python3 run_ikh.py                                   # seeds 42 43 44, results in build/
    python3 run_ikh.py --out DIR --ubtrace FILE          # also the viewer recording (08:00-08:15)
    python3 -m pytest -q test_ikh_mongol.py

| File | What it is |
|---|---|
| `nodes.nod.xml`, `edges.edg.xml`, `connections.con.xml` | the road map, written by hand |
| `ikh_junction.py` | turns, light phases, crossings, driver settings, list of facts |
| `ikh_flows.py`, `flows.json` | cars per hour for each turn (MODEL ESTIMATE) |
| `run_ikh.py` | simulates, records, measures, runs the automatic checks |
| `../pilot_*.py` | code shared with junction 1 |

## Which way round is the drawing?
The plan draws the four phases with arrows but names no streets. We read it **north-up** (ASSUMED,
but several things agree):
1. The small compass beside the table has north at the top.
2. The written reason says the light "from the south, all directions" overloaded the other sides, so
   the plan was changed. The phase that disappeared gives all three directions from the **bottom**.
3. The old drawing has small slanted arrows in the top-left and bottom-right corners. The map has slip
   roads in exactly the north-west and south-east corners.
4. People walking then only ever meet turning cars.

Points 3 and 4 would also fit the drawing turned upside down; points 1 and 2 rule that out. A quarter
turn does not fit. The streets are turned 20-30 degrees: "north" is the Ikh Mongol arm
heading north-north-west, "east" the avenue heading east-north-east.

## The light plan (VERIFIED, from a blurred picture)
Signal plan change decision of 2022-03-09, current plan (table 2), seconds:

| time | P1 | P2 | P3 | P4 | cycle |
|---|---|---|---|---|---|
| 00-06 | 19 | 31 | 25 | 25 | 100 |
| **06-10** | **25** | **45** | **35** | **25** | **130** |
| 10-17 | 25 | 48 | 32 | 25 | 130 |
| 17-22 | 25 | 45 | 35 | 25 | 130 |
| 22-24 | 19 | 31 | 25 | 25 | 100 |

P1: the two opposite left turns from Ikh Mongol. P2: Ikh Mongol straight, both ways (people cross the
avenue). P3: everything from the east (people cross the north arm). P4: everything from the west
(people cross the south arm).

Hard to read: P2 for 10-17 could be 48 or 49, and several 5s and 6s look alike. In every row the
reading above adds up to the printed cycle. Yellow 3 s inside each phase is ASSUMED; no all red (REPORTED, see "All red").

## Lanes
| Arm | Arriving | Leaving | Status |
|---|---|---|---|
| west | 2 lanes, then 4: left, through, through, right | 2 | MAPPED |
| east | 2 (kerb: right+straight, other: straight+left) | 2 | count MAPPED, turns ASSUMED |
| north | 2, both straight; left turn put on the inner lane; right turn by slip road | 2 | MAPPED; left lane ASSUMED |
| south | **1** (straight+left); right turn by slip road | **1** | MAPPED |

The two straight lanes from the north both lead into the **one** southbound lane. That is what the map
says; whether it is true on the street is unknown.

Drawing choices (ASSUMED): each slip road starts beside the right-hand lane; the outline of the two
split points is set by hand, because the automatic one used up most of the short road before the light.

## All red (rule written before the run)
*All red* = a moment when every light is red, so the junction can empty before the next green.

- **New base: 0 s.** JICA 2022 p. 117: "all red is not set for the signal phase. As a result, there is no
  time to remove vehicles from the intersection". This is **REPORTED**: a general statement about the
  city, not checked at this junction.
- The published phase lengths do not change, so the 2 s become green: green = phase length - 3 s yellow.
- **Variant:** `--all-red 2` (the old base, ASSUMED) stays available.
- Seeds 42, 43, 44. Reported for both: finished, waiting outside, longest queue, overlapping cars,
  and cars crossing the stop line on red (yellow beside it).
- If cars overlap in the junction because nothing clears it, that is reported as a fault. It is not cured
  by changing the all red, the demand or the drivers.

Measured afterwards (3 seeds, lowest - highest, 08:00-09:00). No overlaps appeared.

| | old: 2 s all red | new base: 0 s |
|---|---|---|
| finished | 4,113 - 4,141 | 4,279 - 4,332 |
| waiting outside at 09:00 | 1,369 - 1,533 | 1,182 - 1,363 |
| longest queue, cars: west / east / north / south | 101-102 / 80-87 / 84 / 42 | 100 / 75-86 / 84 / 42 |
| overlapping pairs (rectangle test / SUMO's list) | 0 / 0 | 0 / 0 |
| cars crossing the stop line on red / on yellow | 0 / 103-123 | 0 / 89-97 |

"0 on red" counts the light in force in the half second in which the car went over the line. SUMO's
default drivers do not run red lights, so this says nothing about real drivers. Without all red, SUMO's
cars still wait for a car that is in their way inside the junction, so no overlaps does **not** show that
a junction without all red is safe or smooth in reality.

## Results (MODEL ESTIMATE demand, 3 seeds, lowest - highest)
| 08:00-09:00 | |
|---|---|
| cars wanting to travel | 5,777 - 5,922 |
| entered / finished | 4,554-4,595 / 4,279-4,332 |
| still waiting outside the modelled road at 09:00 | 1,182 - 1,363 |
| of which west / east / north / south | 257-298 / 137-174 / 250-345 / 501-576 |
| longest queue in cars, west / east / north / south | 100 / 75-86 / 84 / 42 |
| teleports, overlapping cars | 0, 0 |
| cars standing still over 5 minutes | **0 - 13** |

The queues reach about 300 m back, which is the whole modelled road, so the real queue is this plus
the cars waiting outside. **The junction does not cope on any arm.** Demand was not reduced.

### Wanted against what the plan can pass (06-10, hand method)
lanes x green share of 130 s x 3600 / seconds per car. Green leaves out yellow and all red.

| turn | lanes | green s | wanted /h | passes /h at 2.0 s (2.4 - 1.8 s) | simulation: crossed, mean delay s |
|---|---|---|---|---|---|
| west-east | 2 | 22 | 722 | 609 (508-677) | 680-689, 231-434 |
| west-north (left) | 1 | 22 | 541 | 305 (254-338) | 326-327, 1,108-1,234 |
| west-south | 1 | 22 | 37 | 305 (254-338) | 23-51, 216-374 |
| east-west | 2 | 32 | 507 | 886 (738-985) | 487-493, 102-132 |
| east-south (left) | 1 | 32 | 641 | 443 (369-492) | 488-493, 623-664 |
| north-south | 1 (2 merge) | 42 | 744 | 582 (485-646) | 497-532, 781-1,064 |
| south-north | 1 | 42 | 539 | 582 (485-646) | 355-379, 905-1,161 |
| north-west (slip) | - | no light | 193 | - | 125-152, 791-1,004 |
| south-east (slip) | - | no light | 714 | - | 461-473, 892-1,121 |

The delay includes the wait outside the modelled road. The hand method counts a shared lane in full
for each turn, so it is optimistic. Slip-road cars have long delays mostly because they are stuck in
the same queue as the others before the split.

The model sends **no** left turns from Ikh Mongol (north-east, south-west) and no right turns from
the east. So P1, 25 s of every 130 s, runs empty here, although the official plan has it for those
left turns. Either the model's routes or our reading is wrong.

## Where cars give way
- **North arm, where two lanes merge into one** ('g' on the light): the kerb lane may only go when the
  inner lane leaves a gap. In the old (2 s all red) recording, `N-S.191` waits on green from about 08:09:19.
  **This is probably too strict**: with a full inner lane there is often no gap for minutes. It is why
  up to 13 cars stood over 5 minutes (longest 322 s; with the old 2 s all red: 42 cars, 456 s). Real drivers usually take turns. SUMO has no
  "take turns" setting for a light, so we did not invent one.
- **Slip roads** (MAPPED layout, give-way rule ASSUMED): a slip car waits for traffic on the avenue.
  In the old recording `N-W.46` waits about 30 s at the end of the north slip from 08:05:45.

## Checks (`../../checks`)
Traffic lights, car accounting, overlaps, gridlock and stuck cars PASS on all three seeds. Blocked turns:
INCONCLUSIVE (west-south has too few cars to judge). The check also raises an ALERT: a car from the
north waited 340 s at the front of its lane.

## Unknown: questions for someone who knows the junction
1. South arm: how many lanes arrive at the light, and how many leave southwards? Is there a
   left-turn lane? The model has one of each, from the map.
2. North arm: do two straight lanes really squeeze into one lane? If so, how do drivers merge? Which
   lane turns left?
3. East arm: which lane turns where?
4. Do cars turn left from Ikh Mongol (the plan gives it 25 s)?
5. Do the two slip roads have a light, a give-way sign or a free lane of their own?
6. Is the 2022 plan still running?

Pedestrians are not simulated. Drivers, arrivals and lane changes are as in junction 1.

**Note of 1 January 2027 (entrance check, [audit/entry_check](../../audit/entry_check/README.md)).** "The junction does not cope on any arm" holds for this small model only: 1,182-1,363 cars never got in, and the cut roads are short. It is not a measured capacity.
