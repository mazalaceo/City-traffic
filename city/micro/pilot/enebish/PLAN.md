# 4.2s comparison rules before simulation

ASSUMED SOFTWARE TEST. The supplied benchmark has no static.pkl (VERIFIED by directory listing).
Use variants/examples.py boundary times from the frozen net's length and speed, rounded to seconds,
for **both** drawings. Preserve the pilot cut, repairs, nested 25 and 50 percent, drivers and
0.5 s steps. Use all departures, through at least second 5400. Record from zero.
Seeds 42, 43, 44. No street inference or exam pass.

ASSUMED pass rule for a clean comparison follows variants/README.md. Require identical schedules,
routes and driver settings, no lost cars, removals or teleports and all shared checks PASS.
Any stuck front or gridlock failure is a lock. Also show the 4.3 three rules against the old
drawing for the correction. Change the converter fallback regardless of outcome (TASK.md).
Compare each alternative separately with 4.2s M1, zero all-red, leading arrow.
Use variants/summary.py per measurement and load. SENSITIVE requires strictly separated seed
ranges, ROBUST requires all six values identical, otherwise CANNOT TELL. Missing measurements
or invalid accounting cannot establish a result. No winner.

ASSUMED expectations. Overlaps may persist at both loads, locks mainly at 50 percent around
junction 2. Expect little direct speed effect because the roundabout rule already limits five
pieces. M2 or M3 may separate the merge counts at 50 percent. Two seconds of all-red taken
from green may increase waiting. The 2023 swap at J1 is already present. Compare with the
reverse order keeping all durations to test that swap. Expect little separation at 25 percent.
No guessing right-on-red approaches or roundabout signals.

## Added after the first six cases, before its own runs: split2

Why: in all four runs that lock in a circle, the first circle inside junction 2 holds a car turning left from
a side road (three times from the south-east, once from the north-west). These left turns have only a give-way
green in our plan. The real plan is UNKNOWN (evidence/junction_facts.csv). split2 gives the two side roads
green one after the other, same cycle (135 s), green shared by lanes with the same rule. Nothing else changes.
ASSUMED expectation: no circle with a side-road left-turner at 50 percent; fewer cars through the avenue,
because the extra yellow and the split take green away; other locks (queues on the exit road) can remain.
Same demand, drivers, seeds, checks and verdict rule. It is a question about an unknown, not a proposal, and
it is not adopted whatever comes out.
