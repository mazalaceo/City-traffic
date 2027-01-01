# Method 1: comparing two maps (frozen 1 January 2027, before any run of it)
Owner decision: `../DECISIONS.md`, 1 January 2027, point 1. SOFTWARE TEST: passing means "not clearly worse in the simulator", never "right".

**One observation = one learning sequence.** A sequence has its own seed. The seed draws a 30 % sample of the 87,841 trips, the drivers' memories and the simulator's dice. Both maps get the same
cars, departure times and trip ends (reference: main-road ends). Mornings inside a sequence follow each other, so together they count as ONE observation.
Remaining limits: all samples come from one trip table, so two samples share about 30 % of their cars. The range covers chance in sampling, driving and learning, not errors in the demand itself.

| choice | value | why (ASSUMED unless stated) |
|---|---|---|
| sequences | 20, seeds 101-120 | owner decision; seeds 42 and 7 were used to plan and are not used again |
| mornings learned | 12, starting without memory | in seeds 42 and 7 the average trip changes by about 3 % or less after morning 12 (F, D) |
| mornings measured | 10, 11, 12 | averaged inside the sequence; less noise, still 20 observations |
| window | 0-5399 s, step 1 s, lift after 300 s standing | as in all runs so far |
| main measure | delay per scheduled car, `README.md` rules | accepted: 90 % range (new map upper bound / reference lower bound) at or below 1.25 AND the sign check at 1.25 %. Failed: the whole range (new lower / reference upper) above 1.25 AND sign check. Otherwise CANNOT TELL |
| secondary | lifts per scheduled car; unfinished cars per scheduled car | limit 1.25; can only reject, by the same two checks. CANNOT TELL does not reject. No events in the reference = not judged, said so |
| diagnostic | cars standing 300 s; mean trip time; distance | reported, no limit |

**Answer:** ACCEPTED = delay accepted and nothing secondary failed. FAILED = delay or a secondary measure failed. INCONCLUSIVE = all else.
The judgement is made once, when all 20 pairs are complete. Before that only health is looked at (crashes, missing files); no stopping early and no added sequences because of the numbers.
A crashed simulation is repeated with the same seed. A sequence that cannot be completed is reported and makes the result INCONCLUSIVE; it is never replaced silently.

Delay is measured against each map's own speed limits. Where the maps differ in speed limits or route length, delay and trip time can disagree; both are shown.

**Comparison 1:** reference = old map `bench60` (F), new = `v25p` (D). Expectation: delay ratio about 0.8 (seeds 42 and 7 gave 120-122 s against 150-157 s), so ACCEPTED is likely. Later maps reuse
the same seeds and the same reference runs, so each later comparison is matched as well. Several maps against one reference: each is judged by itself, and the number of maps tried is always stated.
Old verdicts stay: the learning gate for v25p with building trips is FAILED.
