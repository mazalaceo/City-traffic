# Why building ends change the result

**Every simulation result is a SOFTWARE TEST. No simulation has passed an
exam. These are not measurements of traffic in Ulaanbaatar.**

VERIFIED calculations below use evidence/summary.json, features.csv,
groups.csv, edge_wait.csv, access/summary_groups.csv and access/junctions.csv.
Their source-file fingerprints are retained with each matched day. Spatial
and comparison definitions are ASSUMED in PLAN.md and ACCESS_PLAN.md.
MAPPED road labels have not been verified on the street. SUMO priorities are
VERIFIED model settings, not verified street rules.

The source audit confirms the gap. N plans farther, uses about twice as many
turns and more minor approaches, and loads particular main junctions much
more heavily. Ordinary crowding where cars first enter points the OTHER way:
N starts are more dispersed and have less insertion delay. Some map-sensitive
crossings are disproportionately associated with N lifts. None of those
associations identifies a unique cause, and they cannot be added together.

## The complete supplied comparison

VERIFIED: all sixty supplied runs have complete logs and one trip record for
every scheduled car. Each matched N/D route morning has the same 26,352 car
IDs and departure times. Every source passenger route transition and numeric
endpoint position passed its checks. Each family contains five sequential
learned mornings, each repeated with three SUMO seeds; these are dependent
software repeats, not fifteen independent mornings. Horizon 5399 s and the
source 300 s lift policy are unchanged. N is experimental building-based
street points; D is the main-road development reference.

VERIFIED means per run or per scheduled car, as labelled:

| Family | Lifts/run (range) | Delay bounds, s/car | Standing, s/car | Unfinished/run | Unfinished share |
|---|---:|---:|---:|---:|---:|
| N, 42 | 111.13 (14–393) | 191.51–206.65 | 82.64 | 155.27 | 0.589% |
| D, 42 | 19.40 (2–91) | 120.08–122.59 | 51.58 | 5.20 | 0.020% |
| N, 7 | 111.53 (18–295) | 194.00–210.29 | 83.18 | 105.67 | 0.401% |
| D, 7 | 26.87 (2–185) | 121.52–124.64 | 52.56 | 7.87 | 0.030% |

VERIFIED: lift ratios are 5.73 and 4.15. The N totals include one collision
lift, not only 300 s removals. Six N_s42 car-run instances never entered;
no other family has one. Those six stay in both the unfinished count and
delay bounds. Lifted, removed and unfinished cars are not treated as zero
delay. A source repeat can reverse the lift ordering: day 16, seed +2000
has N=71 and D=91. The complete ensemble, not that one example, is reported.

VERIFIED: distinct lifted car-run totals are N/D=1565/287 (42) and 1622/385
(7), giving ratios 5.45 and 4.21. The brief's 5.7/4.2 corresponds to events;
one car can be lifted repeatedly. The N_s7 unfinished total here is 1585,
not the older split_crossings report's 1583: v52592 in chance1000_19 and
v16428 in chance1000_20 have positive arrival values but vaporized="teleport".
Following compare/measures.py, this audit includes those removed cars as
unfinished and retains their censoring bounds. No car was added or dropped.

## a–c. Longer routes, side-road exposure, main-junction load

VERIFIED five-route-morning mean planned exposures per car:

| Measure | N/D, seed 42 | N/D, seed 7 |
|---|---:|---:|
| External planned distance, m | 7808.8 / 6476.5 | 7832.4 / 6500.3 |
| Non-straight turns | 10.52 / 5.07 | 10.53 / 5.04 |
| Local-street distance, m | 633.35 / 24.43 | 632.77 / 23.99 |
| Map-defined unsignalized minor entries | 2.836 / 1.573 | 2.835 / 1.564 |
| Cars with at least one such minor entry | 98.31% / 74.37% | 98.27% / 74.11% |
| Distinct jointly busiest-20 main nodes on a route | 1.525 / 1.461 | 1.560 / 1.449 |

VERIFIED: the original yielding-movement proxy is 4.37/2.64 and 4.38/2.64;
it includes main-road left turns. The refined minor count compares incoming
model road priorities and excludes lights. Neither establishes actual signs.
External distance omits internal junction paths; it is not actual routeLength.
The simulator's observed duration minus timeLoss averages 662.08/459.95 s
and 664.15/461.69 s, N/D. Thus roughly 202 s of the roughly 274–275 s extra
elapsed trip time is in that ideal-driving component, with roughly 71–72 s
in extra delay. This is an accounting identity in the simulator, not a
counterfactual empty-road experiment or an explanation of lift probability.
VERIFIED: extra cumulative standing is 31.07/30.62 s per car (42/7), only
about 43.5/42.2% of the extra lower delay. The rest is the difference in
non-standing timeLoss and insertion delay. ASSUMED interpretation: a fixed
number of departures does not fix vehicle-time in the network when journeys
last longer. Peak live occupancy itself was not recorded here; duration also
includes lifted-car complications, so no exact occupancy increase is claimed.

VERIFIED: main-junction changes are strongly uneven. For
`cluster_2086224568_280742184`, five-day mean distinct planned cars are
N=2273.0 versus D=1232.0 (seed 42), and 2336.4 versus 1244.8 (seed 7):
about **84.5% and 87.7% more**, with individual-day ratios 1.83–1.90.
These are full-route intentions in the 30% cohort, not passage counts in the
departure hour. The original jointly busiest twenty alone miss this node
in seed 42; the added largest-increase table exposes it. Among the jointly
busiest twenty, per-day ratios range 0.842–1.225 (42) and 0.814–1.896 (7).
The brief's “up to about 50%” is therefore not an upper bound for these
learned route counts. It remains a valid warning against reducing trip totals.

VERIFIED (prior jams3/RESULTS.md, not rerun here): its diagnosed yield turn
wants 27–38 N route visits versus 59–62 D visits, yet N has more local lifts.
Competing traffic and arrival timing differ too. The turn's own volume alone
does not identify why it fails in that prior sample.

VERIFIED arithmetic allocation of extra SOURCE EDGE standing seconds. This
uses only the five original-day seeds per family, because repeats have no
edge output. Edge waiting is a separate SUMO aggregate, not forced to equal
the tripinfo standing total above:

| Model location | N/D seconds per original run, 42 | Share of extra, 42 | N/D seconds per original run, 7 | Share of extra, 7 |
|---|---:|---:|---:|---:|
| Local streets | 164079 / 35990 | 22.87% | 182668 / 38648 | 20.96% |
| Main streets | 1543921 / 1193156 | 62.63% | 1673234 / 1243137 | 62.58% |
| Internal junction paths | 247386 / 171440 | 13.56% | 272516 / 166527 | 15.42% |
| Other/link streets | 64119 / 58872 | 0.94% | 66050 / 58906 | 1.04% |

VERIFIED: those original-run edge totals exceed the corresponding trip
standing totals by 9.76/9.70% (N/D, 42) and 9.67/8.91% (N/D, 7). The reason
is not established here. No correction or forced reconciliation was applied.
The location percentages describe the edge aggregate only; they are not an
exact allocation of the primary trip-standing metric or of all fifteen runs.

## Shares associated with each candidate

VERIFIED paired car-group accounting below. Each group uses the SAME car IDs
on N and D, across all five route mornings and three seed repeats. “Gap share”
means (N group total − D group total)/(N total − D total). It is an arithmetic
association, **not a causal explained fraction**. Groups overlap heavily.
The full CSV gives both arms' raw sizes, all outcomes and delay bounds.
These shares are not causal upper bounds: a queue can delay other cars whose
routes never use the screened feature. Indirect blocking is not attributed.

| Candidate group | Seed | Cohort share | N/D lift share | N/D standing share | N/D unfinished share | Gap share: lifts / standing / unfinished |
|---|---:|---:|---:|---:|---:|---:|
| a: N route farther | 42 | 84.43% | 85.06 / 87.97% | 84.81 / 84.05% | 91.07 / 78.21% | 84.45 / 86.07 / 91.51% |
| a: N route farther | 7 | 84.30% | 81.11 / 86.35% | 83.88 / 84.13% | 90.98 / 70.34% | 79.45 / 83.46 / 92.64% |
| a: N has more turns | 42 | 90.10% | 90.46 / 92.44% | 87.90 / 87.86% | 89.82 / 65.38% | 90.04 / 87.95 / 90.67% |
| a: N has more turns | 7 | 90.05% | 83.80 / 85.86% | 86.44 / 87.63% | 87.51 / 84.75% | 83.15 / 84.41 / 87.73% |
| b: N has more minor entries | 42 | 72.30% | 72.05 / 67.35% | 69.92 / 69.85% | 75.78 / 78.21% | 73.04 / 70.04 / 75.70% |
| b: N has more minor entries | 7 | 72.90% | 67.66 / 65.76% | 70.28 / 70.24% | 77.35 / 75.42% | 68.27 / 70.33 / 77.51% |
| c: N visits more busiest nodes | 42 | 23.56% | 29.57 / 26.80% | 28.54 / 25.26% | 26.88 / 15.38% | 30.16 / 34.00 / 27.28% |
| c: N visits more busiest nodes | 7 | 24.81% | 33.77 / 36.23% | 31.62 / 27.32% | 29.34 / 29.66% | 32.99 / 38.99 / 29.31% |
| e: touches an N-only short edge | 42 | 42.35% | 51.83 / 45.70% | 42.00 / 41.79% | 38.60 / 39.74% | 53.12 / 42.34 / 38.56% |
| e: touches an N-only short edge | 7 | 42.84% | 47.52 / 40.45% | 42.47 / 42.21% | 47.44 / 37.29% | 49.76 / 42.92 / 48.26% |
| e: touches a listed divided crossing | 42 | 3.84% | 20.04 / 2.06% | 4.11 / 3.72% | 2.75 / 0.00% | 23.84 / 4.76 / 2.84% |
| e: touches a listed divided crossing | 7 | 3.99% | 14.94 / 1.99% | 3.66 / 3.62% | 2.71 / 0.00% | 19.06 / 3.72 / 2.93% |
| e: initial N U-turn | 42 | 14.26% | 13.14 / 12.03% | 14.07 / 14.11% | 15.59 / 21.79% | 13.37 / 14.01 / 15.37% |
| e: initial N U-turn | 7 | 14.23% | 13.63 / 11.17% | 14.08 / 14.39% | 14.13 / 5.93% | 14.41 / 13.56 / 14.79% |

VERIFIED: initial U-turn cars are not disproportionate in the N outcomes.
Listed crossings are disproportionate for lifts but account for only about
4% of the standing gap in their exposed car group. An N-only short edge
means unused by D that day; shortness is not proof of a map error. Neither
screen identifies a missing street or proves a physical turn is legal.

VERIFIED logged-location accounting below uses four disjoint MODEL node
categories, in this order: listed crossing, other node touching a <5 m edge,
other main node, other node. For external lanes the downstream junction is
only an association proxy; the lift's position along the lane is UNKNOWN.
Internal lanes identify their junction. Counts are events over fifteen runs.

| Associated model node | N/D events, 42 | Share of lift excess, 42 | N/D events, 7 | Share of lift excess, 7 |
|---|---:|---:|---:|---:|
| Listed divided crossing | 294 / 0 | 21.37% | 232 / 0 | 18.27% |
| Other node touching a short edge | 795 / 198 | 43.39% | 787 / 231 | 43.78% |
| Other main node | 558 / 93 | 33.79% | 605 / 172 | 34.09% |
| Other node | 20 / 0 | 1.45% | 49 / 0 | 3.86% |

These associated node categories locate roughly 62–65% of the excess lifts
at crossing/short-edge nodes. They do not prove those short edges caused the
stops, or establish where the cars stopped. The exposed-car table and this
event-location table answer different questions and must not be combined.

VERIFIED (prior split_crossings/RESULTS.md, not rerun here): at sixteen
crossings, N_s42 local lifts fell from 190 to 0 with joined and to 1 with
closed, but neither drawing met the full city rule for both seeds. Local removal of a symptom
did not establish an overall improvement. That result supports caution,
not an accepted closure or join; its sixteen-site definition differs from
the twenty-two-crossing association screen above.

## d. Where cars enter and leave

VERIFIED: N uses about 18,000 directed start pieces per morning versus
about 427 D pieces. At the ASSUMED threshold of at least one scheduled car
per street metre, **zero N starts** are dense, versus 69.74/69.76% of D
starts (42/7). Dense N ends affect 0.057/0.000% of cars, versus
74.46/73.71% of D ends. Those facts do not support general N endpoint
concentration as the cause of its larger gap. Exact group outcome shares
for dense/short/near-junction ends remain in groups.csv; absent groups have
zero cars and zero associated outcomes, not an estimated safe queue.

VERIFIED: N starts within 7.5 m of either model edge end are 21.35/21.49%;
N destinations are 25.08/24.90%. All D ends satisfy this position proxy,
partly because default starting position is 5.1 m. Edge ends are not surveyed
junction limits, so this proxy cannot certify a safe or unsafe entrance.
Recorded nonnegative departDelay averages only 0.148/0.204 s for N against
1.308/1.395 s for D. These source fields include the six never-entered
instances' waiting, also guaranteed in the full delay bounds. First-edge residence is about 22 s for N
against 7 s for D; it includes driving, not only queues. There is no per-step
source recording proving a specific first-edge queue caused a later lift.

VERIFIED (trip_ends.py): the original generator chooses best departure lane,
standstill on local streets and maximum speed on main streets. These are
ASSUMED access policies, not observed manoeuvres. The mixtures retain the
supplied N instructions; a separate lane/speed-policy-only test was not run.

VERIFIED endpoint-group outcome shares below are N/D within each arm. These
groups have different memberships across arms, so their shares are not
paired causal effects. Short endpoint street means under 50 m, not the
under-5 m map-fault screen. Near means within 7.5 m of an edge end.

| Seed | Endpoint group | Cars | Lifts | Standing | Unfinished |
|---|---|---:|---:|---:|---:|
| 42 | Near start | 21.35 / 100.00% | 19.68 / 100.00% | 21.26 / 100.00% | 16.70 / 100.00% |
| 42 | Near end | 25.08 / 100.00% | 26.69 / 100.00% | 24.74 / 100.00% | 22.07 / 100.00% |
| 42 | Short start street | 16.68 / 45.15% | 15.66 / 50.86% | 16.45 / 46.00% | 10.86 / 61.54% |
| 42 | Short end street | 20.83 / 39.99% | 23.04 / 27.15% | 21.26 / 39.20% | 18.94 / 60.26% |
| 42 | Dense start street | 0.00 / 69.74% | 0.00 / 77.66% | 0.00 / 74.34% | 0.00 / 66.67% |
| 42 | Dense end street | 0.06 / 74.46% | 0.00 / 87.97% | 0.04 / 81.87% | 0.00 / 58.97% |
| 7 | Near start | 21.49 / 100.00% | 21.94 / 100.00% | 20.89 / 100.00% | 15.39 / 100.00% |
| 7 | Near end | 24.90 / 100.00% | 24.93 / 100.00% | 25.19 / 100.00% | 15.08 / 100.00% |
| 7 | Short start street | 16.70 / 45.16% | 16.56 / 48.14% | 16.32 / 47.24% | 9.15 / 43.22% |
| 7 | Short end street | 20.50 / 40.59% | 21.82 / 25.81% | 20.99 / 39.84% | 13.19 / 61.86% |
| 7 | Dense start street | 0.00 / 69.76% | 0.00 / 75.93% | 0.00 / 73.19% | 0.00 / 61.86% |
| 7 | Dense end street | 0.00 / 73.71% | 0.00 / 84.12% | 0.00 / 80.52% | 0.00 / 76.27% |

## f. Time within and after the hour

VERIFIED: N and D departure-bin totals agree exactly. Each cell below is
N/D. Lifts and unfinished counts are means across fifteen runs; delays are
lower seconds per scheduled car in that departure group.

| Seed | Departure minutes | Cars/run | Lifts/run | Delay s/car | Unfinished/run |
|---|---|---:|---:|---:|---:|
| 42 | 0–10 | 4453 | 4.67 / 2.80 | 152.97 / 103.42 | 0.87 / 0.00 |
| 42 | 10–20 | 4508 | 17.47 / 5.00 | 182.62 / 122.93 | 2.33 / 0.00 |
| 42 | 20–30 | 4303 | 22.27 / 3.67 | 204.19 / 123.11 | 13.47 / 0.00 |
| 42 | 30–40 | 4339 | 27.47 / 3.53 | 213.02 / 127.44 | 23.13 / 0.47 |
| 42 | 40–50 | 4360 | 22.67 / 2.80 | 209.48 / 127.82 | 33.20 / 0.80 |
| 42 | 50–60 | 4389 | 16.60 / 1.60 | 188.21 / 116.10 | 82.27 / 3.93 |
| 7 | 0–10 | 4417 | 9.93 / 1.93 | 153.37 / 100.09 | 0.00 / 0.00 |
| 7 | 10–20 | 4455 | 17.07 / 7.87 | 190.62 / 122.76 | 0.07 / 0.07 |
| 7 | 20–30 | 4388 | 21.20 / 7.00 | 206.05 / 129.73 | 4.73 / 0.53 |
| 7 | 30–40 | 4380 | 23.07 / 4.33 | 209.68 / 131.41 | 8.13 / 0.33 |
| 7 | 40–50 | 4351 | 21.53 / 3.33 | 212.58 / 129.78 | 20.80 / 1.00 |
| 7 | 50–60 | 4361 | 18.73 / 2.40 | 192.19 / 115.53 | 71.93 / 5.93 |

VERIFIED: 688/1667 N lifts (42) and 623/1673 (7) occur after 3600 s, versus
54/291 and 110/403 for D. Keeping that tail matters. Later trips have much
more unfinished work at the cutoff, so their lower observed delay cannot
be read as evidence that the late queue cleared. Equal departures do not
imply equal arrival times at distant junctions. No demand was shifted in time.

## Controlled endpoint mixtures

ASSUMED fixed-route diagnostic on day 20 of N_s42 and N_s7: move eligible
local starts to the first non-link tertiary-or-higher edge of their learned
route, local destinations to the last such edge, or both. Every car and
departure stays. The untouched side's attributes and the remaining route
core stay exact; no route learning is repeated. New starts use position zero
and keep that N car's original requested speed; new ends use full edge length.
The car's zone LABELS stay exact, but the moved point is not geographically
screened to remain within that zone. This is not a nearest-street or actual
building-entrance assignment, and is not proposed as a replacement demand.
VERIFIED declaration correction: the original published lift counts were
already visible before the plan. The controlled selection/rules preceded new
controlled outcomes, but were not blinded to source outcomes; DECLARATION.md
records that limitation without changing any case or screen.

VERIFIED completed per-case outcomes are in
[outcomes.md](evidence/mixtures/outcomes.md), including supplied N/D controls,
the unchanged replay and every completed mixture. Raw totals, commands,
settings, fingerprints, memory gates and process durations are in the
individual JSON records. [coverage.json](evidence/mixtures/coverage.json)
lists every missing or failed planned case; no missing result is counted as
zero. The unchanged N_s42 source replay matched every aggregate exactly.
Conditional matched means and arithmetic changes in the day-20 N-D gap are
in [means.md](evidence/mixtures/means.md). They are not estimates of unique
causal shares of the full five-day source gap.

ASSUMED declared directional screen: each arm needs all three seed repeats
in BOTH families, lower mean delay/standing/lifts and no increase in mean
unfinished cars. The screen cannot pass incomplete coverage. Even complete
directional support would only concern these fixed-route bundles, not a
unique cause, a physically justified access rule, the owner's twenty-morning
map comparison, or an exam. Moving an endpoint removes turns, distance and
local interactions together, changes insertion/arrival timing and can remove
a car at an artificial main-road boundary. No inferred benefit justifies
that boundary on a real street.

VERIFIED final coverage: **19 completed simulations: one unchanged replay
and all 18 mixtures**. The first session stopped after 12 mixtures at its
three-hour computing cap; finish.py ran the six missing N_s7 cases later with
a second allowance that did not depend on any result. All three arms meet the
declared directional screen in both families. That supports a direction only.

VERIFIED conditional day-20 means below. “Move” means moving those local
ends onto the retained main-road route. Delay is the mean LOWER bound;
upper bounds and every individual case remain in the linked evidence.

| Family | Move | Repeats | Lifts N → mixture | Standing s/car N → mixture | Lower delay s/car N → mixture | Unfinished/run N → mixture |
|---|---|---:|---:|---:|---:|---:|
| N_s42 | starts | 3 | 139.00 → 64.00 | 88.19 → 67.86 | 197.00 → 161.49 | 224.00 → 38.67 |
| N_s42 | ends | 3 | 139.00 → 27.33 | 88.19 → 61.97 | 197.00 → 156.28 | 224.00 → 40.67 |
| N_s42 | both | 3 | 139.00 → 70.00 | 88.19 → 72.60 | 197.00 → 154.16 | 224.00 → 96.00 |
| N_s7 | starts | 3 | 190.33 → 100.33 | 98.62 → 72.18 | 209.82 → 166.75 | 125.00 → 59.00 |
| N_s7 | ends | 3 | 190.33 → 50.67 | 98.62 → 68.30 | 209.82 → 164.80 | 125.00 → 42.33 |
| N_s7 | both | 3 | 190.33 → 73.67 | 98.62 → 81.59 | 209.82 → 165.20 | 125.00 → 33.67 |

VERIFIED arithmetic gap changes for N_s42, using its three matched D
controls: starts remove 60.32% of its lift gap, 52.25% of standing, 44.07% of
lower delay and 84.63% of unfinished; ends remove 89.81/67.37/50.52/83.71%;
both remove 55.50/40.06/53.16/58.45%, in the same order. These are conditional
accounting changes for this day, not causal fractions of the five-day gap.
They overlap and must not be summed. For N_s7 (three repeats): starts
48.65/51.64/45.33/55.00%, ends 75.50/59.21/47.38/68.89%, both
63.06/33.27/46.96/76.11%.

VERIFIED failures/nulls retained: N_s42 ends at +2000 increases lifts 24→32.
N_s42 both at +2000 increases lifts 24→188 and unfinished 71→249, reversing
the apparent benefit of its first two repeats. N_s7 at offset 0: starts increases
unfinished 62→63; both increases lifts 82→142, standing and lower delay,
while unfinished stays 62. Removing more local access is not uniformly better
in these observed cases, and neither point means nor selected good runs
select a repair.

VERIFIED (evidence/mixtures/budget.json and evidence/checks.json), first
session only: completed
SUMO processes total 8473.438 s;
longest 733.849 s; minimum pre-run available memory 4756 MB. Every process
uses one thread and all 26,352 cars. The stored budget counter is 10745.32 s,
including a conservative 2100 s analysis reservation, not an exact measured
analysis time. Its pytest had one failure, the planned-coverage assertion;
that assertion is unchanged and passes now that all cases exist.
The review rerun is retained in evidence/review/pytest.txt. REVIEW.md explains
the safeguards added afterwards and the incomplete task requirements.
The recorded counter does not independently establish total historical
computing: some final preparation/record-saving overhead was not timed,
and analysis used a reservation. No new city simulation was run in review.

## What remains unexplained and what can change

ASSUMED interpretation: longer and more turning-intensive routes increase
opportunities for interactions, while particular main junctions receive
much more intended traffic. The observed groups cannot separate route length,
arrival timing, learning history, lane choice, local yielding and map faults.
The existing N/D learning histories also differ; no observation here identifies
which endpoint rule is closer to reality. No exact unique causal share of
the total lift, standing or unfinished gap has been established by source
accounting. Missing streets, real parking access, actual signal control,
true priorities and exact lifted-car positions remain UNKNOWN.
Actual distance driven by street class was not measured; the small-street
distances above are planned exposure. Endpoint queues are only proxies,
and missing streets were not independently audited. Question 1 is therefore
partly answered descriptively, rather than a complete causal explanation.

VERIFIED: CHANGES.md lists the mapped evidence and missing evidence for
every candidate. RECALIBRATION.md specifies a training-only refit, fixed
trip totals/capacity, code changes, objective, grouped validation, over-fitting
checks and a new unopened exam. No repair, parameter fit or real-traffic
claim is supplied. D remains the owner's development reference and N the
experimental track. Every prior failed map check remains a failure.
