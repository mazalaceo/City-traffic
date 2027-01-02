# Round 4 for R43 (Хайлааст): written 2 January 2027, 11:55 UTC, before its data exist

SOFTWARE TEST. No car-by-car simulation has passed an exam. All light timings are ASSUMED.

**Round 3 stands as it is:** `rule` and `alternative` = NO EXTRA FAULT SHOWN (limit 0.0167; collisions p = 0.031).

**Why another test, when round 3 was passed.** With the light `rule` there were 9 collisions in 5 of 20 mornings, without the light none.
I looked at all nine. They are one event, repeated: a car turning left from the west (movement 16) and an oncoming car going straight, which
changed from the outer to the inner lane INSIDE the crossing. The turning car had judged the inner lane to be free. Our joined crossing is 63 m long,
so SUMO lets cars change lanes in it. The test was too coarse to call this a fault. I do not put a light with a known fault into the map, so this is a
STRICTER condition than round 3, not a second chance.

**The repair.** No lane changes inside this one crossing (movements 1, 6, 10 and 14, nine pieces of lane). Tried on the five mornings with collisions:
9 before, 0 after, average delay 26.5-28.0 s before and 26.4-28.0 s after. These five were used to design it and prove nothing.
ASSUMED: that drivers stay in lane there. The repair was not chosen because of delay.

**Data this crossing was never tested with.** Morning 11 of the 20 D sequences of comparison 1 (random numbers 101 to 120), each repeated once to get arrival times;
a repeat must be identical. The comparison judge has already read these mornings as averages for the whole city, but nobody looked at this crossing in them.

**Cases:** `none`, `none2` (control), `rule` (as in round 3), `fixed` (`rule` with the repair). Tests, limits and the definition of stacked cars as in PLAN3.md.

**Decision, fixed now.** R43 enters the PROVISIONAL map with `fixed` only if `fixed` = NO EXTRA FAULT SHOWN and it has at most 1 collision in all 20 mornings (ASSUMED limit).
Otherwise R43 stays out. `rule` without the repair does not enter in any case. One run; its verdict is final for this drawing.
