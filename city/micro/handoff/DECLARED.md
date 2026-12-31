# Declared before any run (2026-12-31 11:15 UTC)

Software test of the new city map v24 with learned routes. Not a traffic result. v24 is not accepted and this
test alone cannot accept it. It is an ADDITIONAL test; it does not replace the load test with empty-road routes.

## Arms (26,352 trips = the load test's 30 % sample; the seed picks the sample and all the dice)
- F: frozen map, frozen trip ends (trip = id, departure, first road, last road, as control.py writes it).
- N: v24 map, building-door trips (v24 routes file sampled with loadtest.sample, its depart/arrive settings kept).
- Seeds 42 and 7. Same trip ids and departure times in F and N (checked before the runs).
- Difference left in on purpose: N cars carry departLane/departPos/arrivalPos, F cars carry none, exactly as
  in the load-test numbers quoted (213 / 337 against 1,778 / 1,586).

## Settings
All learning defaults, identical in every run (reroute_share 0, teleport 300 s, day 1 = the learning code's own
empty-road routes, so morning 1 is close to but not the same as the load test's duarouter routes; morning ends
at last departure + 1800 s, not at 7200 s as in the load test). keep_raw_days 5 (disk only).

## Number of mornings
20 for every run. It may be lowered ONLY on computing time, decided from the seconds one morning takes and
before any teleport or "can save" number is compared: if 20 would need over 10 hours, I report and ask.
The stop rule is not used to stop. "converged" is written only if the rule itself says so.

## Gate
Mean teleports per morning over mornings 16-20. PASS only if N <= 1.25 x F for seed 42 AND for seed 7.
If N fails: one diagnosis run, v24 map with the frozen trip ends, seed 42, 20 mornings. If it is <= 1.25 x F
(seed 42) the failure goes with the building-door trip ends; if above, the v24 map fails by itself.
If N passes: stop.

## My expectations (guesses)
| | seed 42 | seed 7 |
|---|---|---|
| F, teleports per morning, mean of 16-20 | 30 - 150 | 50 - 200 |
| N, the same | 250 - 900 | 250 - 900 |
| N / F | 2 - 8 | 2 - 8 |
- Gate: FAIL on both seeds (I give a PASS about 1 chance in 7).
- Learning cuts N's teleports from 1,600-1,800 to under half, so a large part of the overload IS a product of
  empty-road routes, but not all of it: the second junction (47.92156, 106.84668) stays among N's five worst.
- can save at morning 20: F 0.08 - 0.18, N 0.10 - 0.25. No run is "converged".
- Diagnosis run, if needed: 1.0 - 2.5 times F (I cannot say which side of 1.25).
- One morning: F 4 - 7 minutes, N 8 - 20 minutes.
