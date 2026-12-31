# Junction repairs on the new working map v25p (31 December 2026)

**SOFTWARE TEST. No simulation of single cars has taken an exam; nothing here is a forecast or a fact about the street.**
Rules and expectations: [PLAN_v25p.md](PLAN_v25p.md). Words and places: [README.md](README.md). All numbers: `results_v25p/`.

## Plain summary
- **No repair is accepted on v25p.** `accepted.json` keeps its meaning for the frozen map only.
- At full traffic the test cannot decide: the unrepaired copies lock as well, at other junctions in every seed. An unchanged drawing compared with
  itself (another seed) would fail "new lock at a neighbour" in 69 of 72 comparisons.
- With fewer cars, chosen from the unrepaired copies only, **places 8 and 10 lose every overlap and nothing gets worse**. The formal verdict is still
  INCONCLUSIVE, because the service test cannot judge a turn without a lasting queue. The same cars get through as before.
- Seeds 49 and 50 have not been used.

## First round: all visits, one hour, seeds 42, 43, 44
"Repeated overlaps" = collision pairs seen in at least two seeds, added up. "Locked" = runs with a lock at the junction itself.

| place | trial | repeated overlaps before, after | cars through before | after | locked before, after | verdict, reasons |
|---|---|---|---|---|---|---|
| 1 | SWall | 0, 0 | 1,037-1,988 | 969-1,548 | 0, 0 | FAIL: strict overlaps, neighbour, service. The old fault does not repeat here |
| 2 | S | 59, 2 | 1,288-1,361 | 783-1,351 | 1, 3 | FAIL: stuck, neighbour, choke, a turn with no car |
| 3 | Wall | 5, 4 | 1,507-2,168 | 1,163-1,828 | 3, 3 | FAIL: overlaps stay, stuck, neighbour, service. The join was impossible: six trips end on a road it removes |
| 4 | J, U-turn allowed / banned | 112, 0 / 0 | 623-1,524 | 228-299 / 202-260 | 3, 3 / 3 | FAIL: new pairs, stuck, neighbour, service |
| 5 | reversed priority / zipper | 0, 0 / 0 | 248-249 | 242-360 / 72-245 | 0, 0 / 1 | FAIL. Cars through is SENSITIVE to the unknown rule |
| 6 | S | 137, 107 | 660-1,162 | 667-862 | 2, 3 | FAIL: overlaps stay, new pair, stuck and more |
| 7 | light 10 s earlier / later | 0, 0 / 0 | 1,404-1,776 | 1,102-1,844 / 1,429-1,706 | 0, 0 / 0 | FAIL. The new map's own light already removed the old overlaps |
| 8 | Wall | 27, 0 | 133-2,211 | 3,825-3,872 | 3, 0 | FAIL: neighbour only |
| 9 | curve | 0, 0 | 3,851-4,120 | 4,043-4,127 | 1, 2 | FAIL: stuck, neighbour, service. The old overlap does not repeat here |
| 10 | W | 41, 0 | 807-963 | 892-965 | 0, 0 | FAIL: neighbour only |
| 11 | SWall | 0, 0 | 1,812-2,323 | 2,292-2,426 | 0, 0 | FAIL: neighbour, choke, service. 131-202 overlapping rectangles become 117-137 |
| 12 | mapped left-turn ban | 0, 0 | 513-926 | 565-993 | 3, 3 | FAIL: strict overlaps, stuck, neighbour |

## Second round: fewer cars (diagnosis, `share.py`)
| place | share of visits | repeated overlaps before, after | cars through before | after | verdict |
|---|---|---|---|---|---|
| 8 | 25 % | 5, 0 | 2,128-2,136 | 2,128-2,136 | INCONCLUSIVE: only the service test is open |
| 10 | 75 % | 29, 0 | 745-746 | 745-746 | INCONCLUSIVE: only the service test is open |
| 11 | 50 % | 0, 0 | 3,032-3,132 | 3,121-3,158 | Cannot be judged: no repeated overlap to remove. One run locks at a neighbour |
| 1, 2, 6 | none | | | | Cannot be judged: the unrepaired copy locks even at 25 % |

Expected were passes at 8 and 10; for 2 and 6 the overlaps stay visible at every share, but so do the locks.

## What this says about the map
The copies carry the visits of all trips, with routes planned on empty roads. That is more than these streets take in the simulation. Places 1, 2 and 6 lock even
with a quarter of the cars, so there the cause is not only the amount of traffic (next section).

## Why places 1, 2 and 6 lock with few cars: crossings the map cuts in two (`MEDIAN_PLAN.md`, `median.py`)
Same cars (25 % of the visits), seeds 42-46, one hour. `same` = rebuilt without a change, `joined` = the two junctions of ONE small crossing made one.

| place | copy | seeds with a lock | first lock at that crossing | cars finished | mean trip, s |
|---|---|---|---|---|---|
| 2 | same | 5 of 5 | 5 of 5 | 2,023-2,067 of 2,170 | 115-131 |
| 2 | joined | **0 of 5** | 0 | 2,098-2,103 | 102-103 |
| 6 | same | 3 of 5 | 3 of 3 | 2,354-3,800 of 3,899 | 98-452 |
| 6 | joined | **0 of 5** | 0 | 3,787-3,799 | 97-98 |

By the rule written before the runs the piece is THE cause of the locks at both places at this traffic level. No repeated overlap appears at the new junction. Place 6 was
expected to lock elsewhere as well; that expectation was wrong. Not shown: full traffic, place 1 (one half has a light), other places, the whole city.
**This is not an accepted repair.** The two halves lie 9.5 and 19 m apart. Whether the opening exists, whether cars may cross or turn there, and whether a
car can wait in the middle is UNKNOWN per place. A crossing with room to wait, or none at all, are alternatives that must be tested the same way.

## Not done
- The 90-minute comparison of the left turn at place 1 (the drawing it needs did not pass).
- All accepted repairs together on one map (there are none). `apply_v25p.py` is ready for that; it needs a list `accepted_v25p.json`.

## Open for the owner and the adviser
May a repair that removes the fault and passes every other test at reduced traffic be used in the working map, marked "tested at reduced traffic only"?
And does "the same cars get through as before" settle the service test when there is no queue? If yes to both, places 8 and 10 go to seeds 49 and 50 first.
