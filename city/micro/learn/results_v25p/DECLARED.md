# Declared before any run on corrected maps (2026-12-31 13:41 UTC)

Software test only, not a traffic result; it cannot accept v24 by itself.
Same plan as ../v24/DECLARED.md: arms F (corrected frozen map, frozen trip ends) and N (corrected v24, building-door
trips), seeds 42 and 7, same trip ids and departures, learning defaults, reroute_share 0, teleport 300, 20 mornings
each, stop rule not used to stop.
GATE: mean teleports of mornings 16-20, N <= 1.25 x F, both seeds. If N fails: one diagnosis run (D_s42, corrected
v24 with the frozen trip ends). If it passes: nothing more.

Expectations (NOT blind: I have seen the wrong-speed runs): F 20 - 90, N 60 - 300 teleports per morning, mean of
16-20; N / F 2 - 6; gate FAIL (a PASS about 1 chance in 7).

# Addendum, before any run (2026-12-31 15:21 UTC, main session)
- Maps: F = bench60 (frozen map, speeds only corrected). N = v25p (v24, speeds only corrected). v25 from source is not used.
- Learning code: commit 92d110c (rules version 3: savings in driving seconds, exact counts, search error reported). Both arms use it.
- Everything else as above. Same gate, both seeds, mean of mornings 16-20, N <= 1.25 x F. Counted in teleports (lifts) as declared,
  and also in distinct cars for information; the verdict uses the declared count.
- New condition, set before running: a run is only judged if every morning's sampled search error is known (method and misses printed)
  and all 20 mornings are complete.
- Expectation of the main session (not blind): N/F between 1.2 and 4 because the new map's trips start at buildings; PASS about 1 in 6.

# Addendum, after D_s42 finished (2027-01-01 03:05 UTC), before the runs named here
D_s42 (v25p, main-road trip ends): mornings 16-20: 8, 4, 28, 19, 14 lifts, mean 14.6. F_s42 69.2, N_s42 53.4. One seed and five mornings are weak (chance test), so:
- the same chance test for D_s42 (mornings 16-20, SUMO seed + 1000 and + 2000), and one more learning run D_s7 with its chance test. Exploratory: the gate verdict stays FAIL.
- Reading, 15 runs per arm, 90 % range of the ratio of sums (bootstrap as in split_crossings/matched.py), both seeds needed:
  D / F whole range at most 1.25: "with the old trip ends the new map lifts no more cars than the old map, after learning".
  N / D whole range above 1.25: "the building trips, on this map, are what lifts more cars". Anything else: cannot tell.
- It would NOT show that the map is right or accepted, and not that main-road trip ends are more realistic: real trips do start at buildings.
- Expectation: both hold for seed 42; for seed 7 about 2 in 3.
