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
reading above adds up to the printed cycle. Yellow 3 s and all red 2 s inside each phase are ASSUMED.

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

## Results (MODEL ESTIMATE demand, 3 seeds, lowest - highest)
| 08:00-09:00 | |
|---|---|
| cars wanting to travel | 5,777 - 5,922 |
| entered / finished | 4,389-4,415 / 4,113-4,141 |
| still waiting outside the modelled road at 09:00 | 1,369 - 1,533 |
| of which west / east / north / south | 332-377 / 174-207 / 325-395 / 505-581 |
| longest queue in cars, west / east / north / south | 101-102 / 80-87 / 84 / 42 |
| teleports, overlapping cars | 0, 0 |
| cars standing still over 5 minutes | **0 - 42** |

The queues reach about 300 m back, which is the whole modelled road, so the real queue is this plus
the cars waiting outside. **The junction does not cope on any arm.** Demand was not reduced.

### Wanted against what the plan can pass (06-10, hand method)
lanes x green share of 130 s x 3600 / seconds per car. Green leaves out yellow and all red.

| turn | lanes | green s | wanted /h | passes /h at 2.0 s (2.4 - 1.8 s) | simulation: crossed, mean delay s |
|---|---|---|---|---|---|
| west-east | 2 | 20 | 722 | 554 (462-615) | 643-650, 339-587 |
| west-north (left) | 1 | 20 | 541 | 277 (231-308) | 296-298, 1,302-1,421 |
| west-south | 1 | 20 | 37 | 277 (231-308) | 24-48, 326-527 |
| east-west | 2 | 30 | 507 | 831 (692-923) | 482-488, 159-210 |
| east-south (left) | 1 | 30 | 641 | 415 (346-462) | 463-464, 735-798 |
| north-south | 1 (2 merge) | 40 | 744 | 554 (462-615) | 456-487, 971-1,070 |
| south-north | 1 | 40 | 539 | 554 (462-615) | 353-374, 952-1,174 |
| north-west (slip) | - | no light | 193 | - | 121-137, 935-1,007 |
| south-east (slip) | - | no light | 714 | - | 455-472, 938-1,129 |

The delay includes the wait outside the modelled road. The hand method counts a shared lane in full
for each turn, so it is optimistic. Slip-road cars have long delays mostly because they are stuck in
the same queue as the others before the split.

The model sends **no** left turns from Ikh Mongol (north-east, south-west) and no right turns from
the east. So P1, 25 s of every 130 s, runs empty here, although the official plan has it for those
left turns. Either the model's routes or our reading is wrong.

## Where cars give way
- **North arm, where two lanes merge into one** ('g' on the light): the kerb lane may only go when the
  inner lane leaves a gap. In the recording, `N-S.191` waits on green from about 08:09:19.
  **This is probably too strict**: with a full inner lane there is often no gap for minutes. It is why
  up to 42 cars stood over 5 minutes (longest 456 s). Real drivers usually take turns. SUMO has no
  "take turns" setting for a light, so we did not invent one.
- **Slip roads** (MAPPED layout, give-way rule ASSUMED): a slip car waits for traffic on the avenue.
  In the recording `N-W.46` waits about 30 s at the end of the north slip from 08:05:45.

## Checks (`../../checks`)
Traffic lights, car accounting, overlaps and gridlock PASS on all three seeds. Blocked turns:
INCONCLUSIVE (west-south has too few cars to judge). The check also raises an ALERT: a car from the
north waited 475 s at the front of its lane.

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
