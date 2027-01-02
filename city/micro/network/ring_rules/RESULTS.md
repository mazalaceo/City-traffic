# Zaisan ring with the owner's corrections: results

2 January 2027. SOFTWARE TEST: no car-by-car simulation of ours has passed an exam (`city/results/exam.txt` is about the static model only), and the
demand is modelled, not counted. Plan written before the runs: `PLAN.md`. 100 test mornings per map (08:00-09:00), seeds 30001-30100, same 3,738 trips.
*Locked morning = a morning in which not every car arrives, because cars block each other for good. Delay = time lost driving plus waiting to enter.*

| Map | Locked mornings of 100 (95 % range) | Mean delay per car (95 % range) |
|---|---|---|
| `old`: illegal left open, all sides two-way | 69 (59-77 %) | 442 s (326-566) |
| `both2`: **illegal left closed**, all sides two-way | 5 (2-11 %) | 113 s (68-170) |
| `west1`: as `both2`, west side one-way | 2 (1-7 %) | 69 s (68-72) |
| `south1`: as `both2`, south side one-way | 1 (0-5 %) | 70 s (63-83) |
| `ring1`: as `both2`, west and south one-way | 2 (1-7 %) | 93 s (69-137) |
| `noslip`: as `both2`, left into the slip road closed (**diagnosis only**) | 0 (0-4 %) | 62 s (60-64) |

In a locked morning the delay of cars that never arrive is counted only up to the end, so those means are too low.

## What it means
1. **The illegal left turn was the main cause.** Closing it, a correction of a fact, takes the locked mornings from 69 to 5 of 100.
2. **The one-way ring is not needed.** `both2`, `west1`, `south1`, `ring1` have overlapping ranges for locked mornings. In the 90 mornings where all corrected
   maps finish, the one-way cases are a little *slower* than `both2`: 7.9 s per car (5.5-10.2), 3.2 s (0.6-5.7), 8.2 s (5.8-10.5).
   The earlier good result of the one-way side study came mostly from its closing of this turn, not shown to come from the one-way rule.
3. **No case is chosen here.** West and south side are UNKNOWN. Until the owner answers, `both2` is used because it changes only what was confirmed.

## Where the locks that are left begin (`first_stuck.py`)
- `both2`, all 5 mornings: a southbound car passes the lights at the bridge and wants to turn left into the slip road 7 m further on
  (`1526814848#0` -> `1513454028#0`). 38 of 3,738 modelled cars do this. With this turn closed: 0 locked. Whether the turn is legal is UNKNOWN; the turn
  stays open until someone who knows the place says so. If it is legal, the drawing of the two crossings (15 m apart) must be repaired instead.
- `south1` 30033 and `ring1` 30067 (one each): the other end of the same slip road, where it joins Дүнжингаравын гудамж 15 m from the lights.
- `west1` 30011 and 30049, `ring1` 30044: the two crossings drawn 5 m apart in the south-west (3166477699 and 10000000058348), already known: a fault of the
  drawing, not of a rule.

## Still wrong in all maps
About 3 to 8 collisions per morning in the simulation, most at one crossing on the north-east of the ring (`13912743044`). Cause: the map lets cars turn back into
a lane only 4.7 m beside their own, which an ordinary car cannot do in one move (`../tight_turns/README.md`). Not repaired: whether the turn exists on the street is UNKNOWN.
This alone is a reason not to read the delays as a forecast.

## Files
`results.csv` (all numbers), `proof.json` (fingerprints of the maps). The benchmark maps `bench60` and `v25p` were compared before and after: unchanged.
