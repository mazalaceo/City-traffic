# Corridor: Bayanburd roundabout, L.Enebish avenue, Eh nyalhas junction (version 2, NOT verified)

About 1.3 km of one avenue with three junctions. A **corridor** is a row of junctions on one road,
simulated together, so that a queue at one can block the next.

**Nothing here is checked against the real street.** No counts, no timings and no lane arrows are
known for these junctions. Do not quote its travel times as facts about Ulaanbaatar.

## Rules fixed before the first run (all our own choices, so all ASSUMED)

| what | rule |
|---|---|
| roads | cut out of the frozen city map (`extract.py`); road names unchanged |
| junction 1 (Eh nyalhas) | light; phases: avenue left arrow, avenue straight and right, side roads (the order is a proposal in TCC 2023 p.34, so ASSUMED) |
| junction 2 (Tasgany ovoo) | light; phases: avenue, side roads; left turns give way |
| Bayanburd | no light; cars on the ring go first |
| left lane at junction 1 | where there is a left arrow, the leftmost lane (next to the middle of the road) is for left turns only |
| cycle | base 135 s = median of the current 06-10 cycles of two other junctions (130, 140; TCC 2022 p.42); short 100 s and long 140 s = shortest and longest cycle in those tables |
| green split | in proportion to the stop-line lanes each phase serves; yellow 3 s, all red 2 s |
| offset between the two lights | 0 s |
| demand | every trip of the frozen city scenario (one hour of departures), cut at the corridor boundary; totals unchanged |
| entry time | departure + LOADED travel time of the static city model up to the boundary (a model estimate). Variant: empty-road times (also a model estimate) |
| measured window | starts when 95% of cars could have reached the corridor plus one crossing, rounded up to 5 minutes; ends at second 3600, when departures end |
| run | seeds 42, 43, 44 (they change only how drivers differ); teleport off; 0.5 s steps |

The long cycle (140 s) is almost the same as the base (135 s): the published tables hold nothing longer.

## Version 2: declared repairs (written before any version 2 run)

Each repair changes the map or the routes and can be switched off on its own. The demand keeps the same
cars, the same entry road, the same exit road and the same entry second.

| repair | rule | switch |
|---|---|---|
| R1 join short pieces | every road under 15 m between two points where roads only split or join is listed below. Joined: `587347976#0` (the 4 m weave) and any piece under 1 m that cars drive on (no car fits in it, so it is a left-over of the map conversion; 1 m ASSUMED). The others stay | `--without join` |
| R2 loop trips | trips that leave the avenue by slip `587347972` and come straight back by slip `587347973` stay on the avenue instead | `--without loops` |
| R3 drawing at merges | where two roads that meet at a point are drawn on top of each other (`587347974`, `427358482#0`), the side road is moved away with the shift rule of `../../network/junction_repair/repair.py` (full 30 m, then fading over 30 m), by the smallest step of 0.5 m that puts lane centres at least 2.8 m apart (3.2 m lane minus 0.4 m slack, ASSUMED). Then 0.7 m of `1191585930#2` is left, with a lane that leads nowhere: it is taken out as in R1, keeping its far end, and the step is measured again. Result: 5.5 m for `587347974`, 7 m for `427358482#0` | `--without shift` |
| R4 left lanes | base: ONE left-only lane per avenue approach (the least a left arrow means), the other two straight, the kerb lane also right. Green split rule unchanged | variant `--two-left-lanes` |
| R5 trip ends | base keeps the trips that end on the 15 m road `24994381`. A variant with better trip ends comes later, not yet run | none |
| R6 order of runs | seed 42, base cycle, first. If it locks: stop, find the first cause, report. If not: seeds 42, 43, 44, then the short cycle and the empty-road times | |
| R7 all red | base: 0 s (**REPORTED**: JICA 2022 p. 117 says UB sets no all red; general, not checked for these junctions). Cycles stay, so the freed seconds go to green. | `--all-red 2` |

**Short roads found (R1)**, lengths as built in version 1, roads with a light at one end left out:

| road | length | decision |
|---|---|---|
| `356298483#2` | 0.20 m | joined: no car fits |
| `441122070#4` | 0.32 m | joined: no car fits |
| `619579988` | 0.77 m | stays: no car uses it |
| `1517094896` | 3.68 m | stays: no car uses it |
| `587347976#0` | 3.98 m | joined: the weave |
| `81339376` | 4.24 m | stays: a crossover between the two directions, mapped as a road of its own (48 cars) |
| `332726687#0` | 6.23 m | stays: a car fits in it, part of a mapped road |
| `356298483#0`, `#1` | 10.6, 13.2 m | stay: a car fits, mapped road at the roundabout |
| `1527901564#0`, `#2` | 10.7, 10.6 m | stay: the same |
| `58269120#1` | 11.1 m | stays: the same |
| `1475201391` | 13.7 m | stays: the same |

**Lock rule** (ASSUMED threshold, written before the run): the run is *locked* if any car does not move for
600 s or longer (more than four light cycles). A long queue that still moves is a result, not a lock.

## Result of version 2 (seed 42, base cycle, loaded arrival times): it STILL LOCKS UP

**These numbers describe a fault, not Ulaanbaatar.** All repairs on, all red 0 s.

- **First cause:** the Bayanburd roundabout, second **1640**. 42 cars stand in one circle, each waiting for
  the next, and never move again: on the ring, out by `198492224#0`, then `332726687#0` > `1475201391` >
  `198492220` > `32297473` and back onto the ring. The cars on `198492220` are making the U-turn
  `198492220` > `32297473` (1,146 trips of the city scenario do; passed to the streets team). Whether the
  lock goes away without that U-turn has **not been tested**.
- It spreads back over junction 2 to junction 1. At second 5400, 1,459 cars had not moved for 10 minutes
  or more.
- So, by rule R6: **seeds 43 and 44, the short cycle, the empty-road times, `--two-left-lanes` and the
  switched-off repairs were not run.**

| seed 42 | version 1 | version 2 |
|---|---|---|
| first lock | second 870, the 4 m weave at junction 1 | second 1640, Bayanburd |
| cars entered / finished by second 5400 | 8,467 / 6,617 | 7,339 / 5,474 |
| waiting outside at second 5400 | 7,909 | 9,037 |
| window 2700-3600: due / got in / finished | 4,128 / 1,330 / 905 | 4,128 / 1,288 / 1,023 |
| overlapping pairs (of which in SUMO's collision list) | 795 (72) | 103 (28) |

Version 2 locks later and elsewhere, but it is **not better overall**: fewer cars got through the run.

**Overlaps left (103 pairs; the run is locked, so none of this is proof of anything):**
- 62 inside junction 1, 60 of them one pair of turns: the left turn from the south
  (`441135502#0` > `587347975#0`) against straight on from the north (`587347976#1` > `1191585930#1`). Both
  have green together, and the waiting left turner is drawn on the other path. This is the "waiting spot"
  fault of `../../network/junction_repair`. Not repaired (not one of the declared repairs).
- 16 and 6 at the split points `2496989353` and `2084990198` before junction 2, the rest in small groups.
- None at the places R1 and R3 repaired.

Checks: lights PASS, car accounting PASS, teleports 0; overlaps FAIL; gridlock FAIL (the ring above);
blocked turns INCONCLUSIVE (one seed).

With the repairs, what junction 1 can pass against what is wanted (ratio above 1 = too much): avenue from
the east, left 3.5-4.7, straight and right 1.2-1.6 (now with the 211 former loop trips); from the west,
straight and right 1.5-2.0. These stay: a queue is a result.

## Result of the first run (seed 42, base cycle, loaded arrival times): the corridor LOCKS UP

**These numbers describe a fault, not Ulaanbaatar.**

- Measured window: second 2700-3600 (08:45-09:00 on the ASSUMED clock). Of the 4128 cars due in it,
  1330 got in and 905 finished. At the end of the run (second 5400) 7909 cars still waited outside.
- **Where it starts:** second 870, north side of junction 1. Road `587347976#0` is 4 m long with
  3 lanes. Cars from the north must move left there to reach the junction, cars from a slip road must
  move right to reach the next slip road. Two cars side by side cannot swap lanes in 4 m, and with
  teleport off (no car is ever lifted away) they stand for ever.
- **Why cars do that:** 211 trips of the frozen scenario leave the avenue by one slip road and come
  straight back by the next, a loop no real driver would make.
- From there the queue spreads over both lights to the edges of the map.
- Also **795 pairs of cars overlap**, mostly where slip roads split off or join (`427358482#0`,
  `587347974`, node `6540676396`). The overlap check FAILS.
- Other checks: light conflicts PASS, car accounting PASS (no car lost), teleports 0, "gridlock rings"
  PASS (that check does not see this kind of lock), blocked turns INCONCLUSIVE (needs 3 seeds).
- **Not run yet:** seeds 43 and 44, the short and long cycle, the empty-road arrival times. They would
  only measure the same lock.

**Even without the lock, junction 1 could not carry this demand** (see `--table-only`; wanted cars per
hour against what can pass, ratio above 1 = too much): avenue from the east, left turn 3.6-4.9; avenue
from the west, straight 1.6-2.1. Two warnings about those:
- 782 of the 1293 left turners END on a 15 m road at the junction (the city model sends trips there).
- The left-only lane (our rule above) takes a third of the straight-on room from the west, where only
  37 cars an hour turn left.

We did not change demand, lanes or timings to cure any of this.

## Known omissions

- **13 local side streets that end on the avenue are left out** (the frozen scenario sends no trips on
  them). No pedestrians, no buses.
- Junction 2: the city map allows left turns from the avenue, the city model allows them too, yet no
  trip uses them. We have not found out why.
- At the roundabout's south arm, cars make the U-turn `198492220` > `32297473` (1,126 in the run), which
  looks like a routing fault. See the result of version 2.
- A light on the south arm of junction 2 (in the city map) is beyond our boundary and not modelled.

## Run it

```
python3 extract.py BENCH/net.xml.gz          # only to cut the roads again (already done)
python3 run.py --bench BENCH --out OUT --table-only
python3 run.py --bench BENCH --out OUT --seeds 42 43 44 --checks --ubtrace OUT/corridor.ubtrace.json
python3 run.py ... --without join loops shift   # switch repairs off (any of the three)
python3 run.py ... --two-left-lanes          # variant R4
python3 run.py ... --all-red 2               # variant R7
python3 -m pytest -q test_enebish.py         # needs no frozen files
```

`BENCH` = the folder with the frozen city files. One seed takes about 15-20 minutes with the checks.
