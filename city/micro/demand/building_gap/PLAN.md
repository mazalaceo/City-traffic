# Plan fixed before the comparisons

ASSUMED diagnostic rules below. All results are SOFTWARE TESTS, not traffic
in Ulaanbaatar; no simulation has passed an exam. No map repair is proposed.

## Candidate explanations and their signatures

| Candidate | Expected measurable signature | Limits |
|---|---|---|
| a. Distance and turns | N routes longer, with more non-straight movements; higher outcomes in long/high-turn groups | Planned exposure is not an experimentally isolated effect |
| b. Street use | More local-street metres and unsignalized yielding entries in N; waiting recorded on these streets | A route's yielding opportunities do not identify an actual blocker |
| c. Main junction load | More distinct planned cars at the same busiest main junctions, with corresponding standing seconds | Planned demand is not actual passage during the hour |
| d. Trip ends | Short/high-density endpoint streets, starts within 7.5 m of an end, insertion delay and first-edge residence | Street points are proxies, not known doors or actual insertion queues |
| e. Map faults | Exposure and lift locations on divided-road crossing pieces, under-5 m pieces, initial U-turns | Missing streets, real restrictions and exact lift position remain unknown |
| f. Time | Matched six ten-minute departure groups, and lift/edge-wait time groups show a growing late gap | Equal departure totals do not imply equal arrival times at junctions |

VERIFIED inputs to check: v25p network, all four learned families days 16-20
and their chance1000/chance2000 repeats. Require unique identical car IDs and
departures between N and D, all car tripinfo records, valid passenger route
adjacency, valid endpoint positions, and completed logs. Missing input is
reported and blocks its comparison; no substitution for a missing morning.
Record input fingerprints and settings, including the 300 s removal policy.
Use the source horizon (expected 5399 s), not an invented completion time.

ASSUMED local street classes: residential, living_street, unclassified,
service, road. Minor-entry proxy: an unsignalized route movement whose usable
passenger connections all have yielding state m; report lane ambiguity.
Short means under 5 m. Near a junction means within 7.5 m of either edge end;
this is a model position proxy, not distance from a surveyed stop line.
Dense means at least 1 scheduled start per edge metre over the cohort.
For a-c use fixed diagnostic bins, and also paired per-car N minus D
exposure groups. For every group report size, lifts, waitingTime, within-window
delay bounds and all unfinished cars, for both seed families. Shares overlap;
never add them or call them causal explained fractions. A route length uses
external edge lengths with start/end positions; internal path length is
reported separately where observed, rather than guessed from an edge route.

ASSUMED primary delay follows compare/measures.py: mean timeLoss plus
insertion delay over ALL scheduled cars; never-entered cars contribute the
whole elapsed window. Lifted/unfinished/removed cars have upper delay equal
to horizon minus scheduled departure. Standing seconds are SUMO waitingTime;
these are cumulative, not a count of continuous 300 s stops. Source edge
outputs locate standing seconds where available. Route exit times measure
first-edge residence, which includes driving and possibly junction traversal.

## Controlled route mixtures

ASSUMED fixed-route diagnostic, not relearning or recalibration. Use N day 20
of BOTH families, selected by day number before reading its outcomes. Preserve
every car, departure, driver attributes and all remaining route adjacency.
Four endpoint states: N unchanged, move starts only, move ends only, move both.
Move an eligible local endpoint along ITS learned route to the first (start)
or last (end) tertiary-or-higher non-link passenger edge. This isolates local
access segments while holding the remaining main-road path fixed. Ends with
no suitable core or with conflicting trim indices remain unchanged, and are
counted. It is not geographic nearest-street access. No trip is removed.
Moved starts use position 0 and best lane; retain the original requested
start speed for that car, to avoid mixing path removal with speed policy.
Moved ends use the edge's full length. Unmoved attributes stay exact.

Run the three mixtures with source SUMO seeds +0,+1000,+2000; compare with the
corresponding supplied unchanged N outputs (six source controls). This is
18 sequential simulations, each at 30% trips, one thread, timeout 1190 s.
Before simulations confirm the unchanged command/route semantics; run an
unchanged replay for one source control if the budget permits. At most 3 h
of total heavy-process wall time including analysis. Check available memory
>=4000 MB and no other visible heavy simulation before each start. Persist
one completed aggregate immediately with fingerprints; resume only unchanged
inputs/commands. Keep working files below 400 MB; final evidence below 2 MB.
If time or memory blocks a run, retain the explicit incomplete status.

ASSUMED pass rule: a mechanism has directional diagnostic support only if
both families' THREE-seed means show lower delay bounds, waiting seconds,
and lifts when its segment is removed, with unfinished cars not increased.
Show all runs and nulls. Even a met screen establishes no causal share of
the entire N-D gap and no repair acceptance; two route mornings cannot meet
the owner's 20-independent-morning comparison gate. Expect mixed/noisy lift
outcomes, and a clearer reduction in standing delay when local access is
removed. Insertion delay may be small despite frequent near-junction starts.
No confidence interval treats these dependent repeats as independent.

## Changes and recalibration

ASSUMED evidence review will separate mapped tags/parking/gates/building use
from unknown entrances, floor counts, restrictions and signal programmes.
No capacity, trip total, priority, removal, impatience or jam-policy change
is authorized. Describe a training-only refit of city/scripts/model.py,
with building-access routing replacing eight main-road connectors; no fitting
run or observation search. Freeze inputs, free parameters, objective, training
validation splits and new sealed exam procedure before any later fit.
