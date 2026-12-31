# Corridor: Bayanburd roundabout, L.Enebish avenue, Eh nyalhas junction (first version, NOT verified)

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
| left lane at junction 1 | where there is a left arrow, the middle lane is for left turns only |
| cycle | base 135 s = median of the current 06-10 cycles of two other junctions (130, 140; TCC 2022 p.42); short 100 s and long 140 s = shortest and longest cycle in those tables |
| green split | in proportion to the stop-line lanes each phase serves; yellow 3 s, all red 2 s |
| offset between the two lights | 0 s |
| demand | every trip of the frozen city scenario (one hour of departures), cut at the corridor boundary; totals unchanged |
| entry time | departure + LOADED travel time of the static city model up to the boundary (a model estimate). Variant: empty-road times (also a model estimate) |
| measured window | starts when 95% of cars could have reached the corridor plus one crossing, rounded up to 5 minutes; ends at second 3600, when departures end |
| run | seeds 42, 43, 44 (they change only how drivers differ); teleport off; 0.5 s steps |

The long cycle (140 s) is almost the same as the base (135 s): the published tables hold nothing longer.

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
- At the roundabout's south-east arm, 1126 cars make a U-turn that looks like a routing fault.
- A light on the south arm of junction 2 (in the city map) is beyond our boundary and not modelled.

## Run it

```
python3 extract.py BENCH/net.xml.gz          # only to cut the roads again (already done)
python3 run.py --bench BENCH --out OUT --table-only
python3 run.py --bench BENCH --out OUT --seeds 42 43 44 --checks --ubtrace OUT/corridor.ubtrace.json
python3 -m pytest -q test_enebish.py         # needs no frozen files
```

`BENCH` = the folder with the frozen city files. One seed takes about 15-20 minutes with the checks.
