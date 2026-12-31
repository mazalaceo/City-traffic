# Can the junctions carry the trips the city model plans?

The car-by-car ("microscopic") pilots get more cars than they can pass. This folder asks, for the whole
city map: **at which junctions do the planned trips want more than any light plan could pass?**

It only reads the frozen city files. It changes nothing in the city model and reads no traffic counts.

**The city model's exam result stays as published: routes 11 %, junctions 11 % (`../../../results/exam.txt`).**
The numbers below are **not measurements of Ulaanbaatar**. They describe the model's 87,841 planned trips on
the map's drawing of the junctions, all leaving within one hour.

## How it is worked out
- Two movements whose paths cross cannot go at the same time, so they must share the hour.
- One lane that runs for the whole hour passes at most 1,800 cars (**ASSUMED** textbook value; also 1,500
  and 2,000).
- We search for the cheapest way to share the hour (the exact form of the "critical lane sum"). If even
  that needs more than one hour, the junction is **over 1.0**: no light plan can serve it.
- Roundabouts: the usual "wait for a gap" formula. Gap 4.0 s and follow-up 2.5 s (generous) to 5.0 s and
  3.2 s (strict), all **ASSUMED**.
- **Generous** reading: every lane may serve every turn, no lost time, perfect lights, opposite left turns
  go together, cars held at a full roundabout entry no longer circle.
- A "junction piece" is one node of the map. Pieces within 80 m (**ASSUMED**) are counted as one **place**.
  Only junctions where two main-road approaches (slip roads included) conflict are counted.
- **Excess** = cars per hour that could not be served. Per place only the worst piece is counted. It is not a
  city-wide count: a car stopped at one junction never reaches the next.

## Result
345 places were checked.

| reading | places over 1.0 / 1.2 / 1.5 | trips that cross one over 1.0 | excess cars/h |
|---|---|---|---|
| **generous** | **8 / 2 / 1** | **37 %** | **4,500** |
| 2,000 per lane | 4 / 2 / 1 | 25 % | 3,400 |
| 1,500 per lane | 24 / 7 / 2 | 64 % | 10,600 |
| 4 s lost per phase (120 s cycle, ASSUMED) | 17 / 3 / 1 | 58 % | 7,400 |
| lanes as the map draws them | 25 / 10 / 2 | 72 % | 10,900 |
| strict (drawn lanes, lost time, strict roundabout) | 41 / 20 / 8 | 79 % | 22,600 |

The eight places of the generous reading (top 30 with coordinates: `results/top30.csv`):

| place (main piece) | latitude, longitude | wanted over can (generous - strict) | excess cars/h |
|---|---|---|---|
| Баянбүрд roundabout (Их тойруу / Э.Галданбошготын гудамж) | 47.92857, 106.90565 | 1.71 - 4.07 | 2,604 |
| Нарны зам, slip road with one lane | 47.91357, 106.87152 | 1.34 - 1.44 | 619 |
| Л.Энэбишийн өргөн чөлөө x Эх нялхасын гудамж | 47.92338, 106.88974 | 1.13 - 1.77 | 469 |
| roundabout at Цагдаагийн академийн өргөн чөлөө / Энх тайвны өргөн чөлөө | 47.91192, 106.97778 | 1.13 - 2.13 | 339 |
| Их тойруу / Л.Энэбишийн өргөн чөлөө, next to Баянбүрд | 47.92770, 106.90438 | 1.06 - 1.14 | 224 |
| Хувьсгалын зам | 47.92574, 106.89517 | 1.10 - 1.18 | 186 |
| Хувьсгалын зам | 47.95364, 106.85257 | 1.03 - 1.10 | 94 |
| Энх тайвны өргөн чөлөө x Их тойруу (light) | 47.91897, 106.94323 | 1.00 - 1.53 | 14 |

**Баянбүрд** holds more than half of the generous excess. Its south entry alone is asked to take 4,671 cars
on 2 lanes (2,335 per lane), more than a road lane can carry even with nothing to give way to. 1,499 of them
come round by Лааганы гудамж, mostly U-turners.

**The two other pilots.** The central post junction (Энх тайваны өргөн чөлөө) is **not** over: 0.66 generous,
0.96 strict. So the pilot's failing north arm is not proof that the demand is impossible; its 2022 signal plan,
lanes and the model's turn flows together do not fit. Их Монгол x Нийслэл хүрээ is on the edge: 0.97 to 1.16.

## Where the excess comes from
One change at a time, generous reading. **The parts overlap, so they do not add up.**

| change | places over 1.0 | excess cars/h | what it says |
|---|---|---|---|
| nothing | 8 | 4,549 | |
| (a) crossing roads do not share (each road on its own, as in the city model) | 2 | 2,410 | about 2,100 (47 %) exists only because crossing roads must take turns; the other 2,400 is too few lanes at an entry |
| (b) same trips leave over 75 / 90 / 120 minutes | 2 / 1 / 0 | 1,202 / 369 / 0 | very sensitive to the one-hour assumption |
| (b) count only the busiest hour of arrivals, starting from an empty city | 2 | 1,467 | what a simulation that starts empty would see |
| (c) needless loops removed (`../working_v2/loops.py`) | 6 | 3,744 | loops cause about 800 (18 %): the Нарны зам slip road and one Хувьсгалын зам place |
| (d) without trips that start or end right next to the junction | 6 | 3,727 | about 800 (18 %) is local trip ends |
| (e) one more lane on every road | 1 | 554 | very sensitive to lane numbers |

- Removing loops does not help Баянбүрд. One short connector there gets worse (1.32 to 1.58).
- (b) "busiest hour" is lower partly because of the empty start. In a real morning, earlier departures would
  still be on the road, so it is not evidence that the true load is lower.
- (d) only tests trip ends **next to** a junction. Whether trip ends on too few streets further away push cars
  through these places was not tested (that needs new routes).

**What cannot be told apart without new data:** too many trips in the hour, departures really spread over
longer, lanes missing from the map (turn pockets, wider entries), wrong routes, and our 1,800 and gap values.
The city model's fit used travel times; fewer trips with less capacity can give similar times.

## What this means for the city model's exam
- The exam stays as published: routes 11 %, junctions 11 %. It compares travel times and junction inflows.
- The city model has no shared junction capacity, and no hard limit at all: 200 road pieces carry more than
  their own capacity in it. Extra cars only make a road slower.
- So passing the exam does **not** show that every junction can physically pass its planned flows.
- At the places above, at least one of these is wrong: the hourly flows, the map's lanes or layout, or our
  assumed values. Which one, this study cannot say. It also does not say the exam was wrong.
- The static model's loads agree with the planned routes (correlation 0.999), so this is not caused by the
  route sampling.

## Options for the owner and advisor (none is done)
| option | cost | risk |
|---|---|---|
| Observe the places: lanes, turn pockets, signals, and cars per hour | small to medium; the owner's time | none for the model. New observations used to adjust it cannot also be its exam |
| Remove the needless loops from the car-by-car demand | small (the tool exists) | some loops may be real slip-lane driving; fixes only part |
| Warm up and cool down the simulation, measure the middle hour | small | removes the empty-start effect, **not** the excess |
| Spread departures over more than an hour (same total) | small to try | needs evidence of the morning's time profile; without it, it is the same as cutting hourly demand |
| A new static model version where crossing roads share junctions | large | many unknown signal plans to assume; solving may get harder; **needs newly measured exam data** |

Simply cutting demand or raising capacity until things look right is not recommended.

## Run it
```
python3 ../working_v2/loops.py --net BENCH/net.xml.gz --routes BENCH/trips_100.rou.xml --out OUT/noloops.rou.xml
python3 study.py --net BENCH/net.xml.gz --routes BENCH/trips_100.rou.xml --static BENCH/static.pkl \
                 --noloops OUT/noloops.rou.xml --out results      # about 1 minute
python3 -m pytest -q test_junction_load.py                        # hand-computed tiny junctions
```
`BENCH` = the folder with the frozen city files.

## Not covered
Queues blocking the junction behind, short turn pockets, pedestrians and weaving would all make things worse.
A map fault that draws a bridge as a crossing, or too few lanes, would make this study too strict. The eight
places have not been checked on the street.

## Recount rules

The study was repeated after the counting code was repaired. Every headline number stayed the same (8 of 345 places,
about 4,500 cars per hour too many). Only the busiest-hour row moved, from 1,450 to 1,467. The version without detours
has 422 junction pieces instead of 425 because the tool that removes detours had been improved in the meantime.

VERIFIED in `study.py`. The busiest hour can start at
any arrival, with the earliest such start winning ties. Count the start and exclude the exact end.
The two route files need the same unique trip IDs, departures and first and last roads. The middle
of a path can change when removing detours. A missing connection stops the study and identifies
the turn. A circulating car is linked to the entry
on that visit, even when it comes back later. A trip that starts on the ring has no earlier entry.

ASSUMED grouping convention. Use the generous main pieces in decreasing order of excess, breaking
ties by load then ID. Attach a piece to the first centre within 80 m or start a place. Add any pieces
unique to other scenarios in ID order. Keep these places across scenarios and limits. Each eligible
piece must belong to exactly one place. Count a place
when any eligible piece qualifies and use its largest eligible excess in that scenario. The trip share
still counts each trip once across all overloaded pieces.
