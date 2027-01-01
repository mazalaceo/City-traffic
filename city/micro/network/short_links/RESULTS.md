# Review of the short-link drawings

**VERIFIED SOFTWARE TESTS**, with sources in `evidence/`. No simulation has
passed an exam. None of these observations measures traffic in Ulaanbaatar.
Every alternative outline is **ASSUMED**, not a surveyed street drawing.

## Structural result

No compliant repair is supplied. Both ROOM constructions fail the declared
7.5 m storage rule. Both JOINED converter trials fail the old movement and
signal requirements. Rejected sparse patches and vector drawings are supplied
for inspection and exact reproduction, not for a city performance test.

VERIFIED (`inventory.json`, `short_links.csv`): 1,033 directed edges satisfy
the declared short-link rule. The thirty untouched N mornings contain 3,340
lifts, including the collision lift. Under the ASSUMED lane-centreline
location model, within-50 m counts range from 1,993 to 2,583 (59.67% to
77.34%) after deduplicating overlapping neighbourhoods. This is a positional bound, not a causal share.
A logged lane can be long: the exact position of its lifted car is UNKNOWN.
The table has both bounds for each link and unique car counts for each of the
ten learned N route mornings. Those files each contain 26,352 cars.

## ROOM

VERIFIED (`drawings.json`), conditional on the ASSUMED width-envelope method
in the README and PLAN. Width defaults to 3.2 m where the map has no explicit
width. Mapped centre lines and model lane counts do not establish physical
kerbs, islands, lane width or stop lines.

| Site / connector | Centre distance, m | Free straight segment, m | Converter lane length, m | Fits 7.5 m? |
|---|---:|---:|---:|---|
| Sambuu / -356298468 | 23.320 | 6.658 | 3.15 | no |
| Sambuu / 356298468 | 23.320 | 6.658 | 10.17 | no: straight screen fails |
| Zaluu / 226346896#1 | 20.706 | 12.292 | 11.47 | yes |
| Zaluu / 159026667#2 | 9.838 | 1.836 | 1.84 | no |
| Zaluu / 134128746#1 | 20.418 | 12.038 | 11.53 | yes |

ROOM therefore does not exist **as this complete-site construction** at either
site. The different north/south drawn lengths at Sambuu are retained, not
replaced by a hand-entered length. The converter follows lane geometry; a
straight centre-distance calculation is not the same as a car path.
VERIFIED: ROOM retains the local lane turns, their priority states, request
tables and semantic light programmes. Its local signal check finds no error.
It still fails storage, so it cannot proceed to repair performance trials.

## JOINED

VERIFIED (`drawings.json`): Sambuu has sixteen composed lane paths crossing
unequal old lamp sequences. For example, `81528773#4` via `-356298468` to
`81528745#0` crosses lamp 5, then lamp 10 or 11 of the shared controller.
Their phase sequences are `rrGyrr` and `rrrrGy`: there is no simultaneous
green. A single entry lamp cannot preserve both. Keeping a second red gate
inside would retain waiting between the old gates.

Zaluu has eight such paths. The old network permits an entry from
`58487153#4~1` to `226346896#1`, then `159026667#2`, then `134128746#1`,
returning to the central light before exiting. Lamp 3 has sequence `gyrr`;
lamp 4 has `rrGy`. Again there is no simultaneous green. These legal paths
cannot be discarded just because they are inconvenient or unobserved in a
particular learned morning.

The simple converter join also loses six old endpoint lane paths at Sambuu;
at Zaluu it loses ten and adds one. It changes the controller/programme.
These are explicit failures, not accepted exceptions. No compliant JOINED
map has been demonstrated. This rejects the tested no-waiting composition;
it does not establish a theorem about every possible SUMO representation.

## What street evidence must settle

**UNKNOWN**: actual lane widths, islands, stop lines, painted lane destinations,
legal return paths, priorities and which heads control each movement.
ROOM would need physically distinct conflict areas and a pocket holding a
whole car clear of both. JOINED would need one continuous conflict area,
without a separate pocket or independently controlling intermediate stop.
Photographs from all approaches and a visit through a complete light cycle
would settle geometry and simultaneous signal states. A short road that is
really short must stay short. No width or signal assumption was selected
because traffic flowed better.

## One-car and TODAY cut-out tests

VERIFIED (`isolation.json`): 126/126 one-car trials passed: 18 Sambuu paths
and 24 Zaluu paths, each at seeds 42, 7, 1042. Every car entered and finished;
none had a lift, collision or 300 s stop. This rejects unconditional route
impossibility for these TODAY paths, not interaction faults or a street model.

VERIFIED (`demand_runs.json`, `reproduction.json`): all 30 TODAY tests ran,
five learned N_s42 mornings times three source-derived seeds at each site.
The following are ranges across the fifteen runs at each site, not confidence
intervals or independent observations of real traffic.

| SOFTWARE TEST measure | Sambuu | Zaluu |
|---|---:|---:|
| Runs with a local 300 s stop | 14/15 | 5/15 |
| Same source morning/seed and failure-lane match | 3/15 | 2/15 |
| Cars standing 300 s anywhere, per run | 0–1,086 | 0–1,090 |
| Not finished, including not inserted | 0–2,599 | 0–1,726 |
| Due cars still not inserted | 0–1,652 | 0–636 |
| Total reference-delay lower bound, seconds | 225,889.70–8,155,592.34 | 201,495.43–5,611,595.22 |
| Runs with unbounded upper delay | 14/15 | 11/15 |
| Overlapping pairs, unchanged existing check | 204–901 | 89–428 |
| Overlap check FAIL | 15/15 | 15/15 |

All cut-out lift counts are zero because teleporting was disabled, as planned;
this is not an improvement claim. The source runs used 300 s removals.
Boundary entry uses the original scheduled departure, not a measured arrival
at the boundary. A pooled source-lane match alone would give 14 and 5 cases;
the audit correctly requires a matching failure lane in the SAME source
morning and seed, giving 3 and 2. Neither match proves the same blocking chain.
Many source bad cases clear here, and some source good cases lock here.
Therefore these cut-outs are only limited software reproductions.

The necessary reproduction gate is met, but every alternative had already
failed structural acceptance. There are no repaired-map one-car or demand
runs, no repaired-map overlap comparison and no "better map" verdict.
Internal speed/geometry non-worsening and complete composed priority
preservation have not been established for any JOINED construction.

## City byte, load and learned-route audits

VERIFIED (`drawings.json`, `loads.json`, `translations.json`): all four
inspection city maps were generated by sparse replacement, with identical
XML bytes outside the permitted elements. An independent road-field audit
checked 10/8 incident roads for Sambuu ROOM/JOINED and 11/8 for Zaluu;
source lane attributes and outer endpoints remained unchanged.
Both ROOM city maps load with zero new warnings; both still fail storage.
Both JOINED maps fail loading: their converter-assigned controller IDs are
unknown to the unchanged source programme bytes. The source programme stayed untouched; no accepted control mapping was found.

All 395,280 source vehicle-route instances (15 mornings) have valid original
edge adjacency. Changes below are summed morning-car instances, not distinct
people, trips across all days, or rerouted demand.

| Site / drawing | Changed car instances | Per-morning range | Untranslatable instances |
|---|---:|---:|---:|
| Sambuu ROOM | 0 | 0 | 0 |
| Sambuu JOINED | 7,701 | 390–661 | 0 |
| Zaluu ROOM | 0 | 0 | 0 |
| Zaluu JOINED | 7,011 | 372–566 | 82 |

Zaluu's failures include routes of the previously diagnosed `v30803` and
`v50218`. No route was dropped, replanned or accepted despite failure.
Sambuu edge-route translation succeeding does not cancel its missing
lane-specific paths or changed signal gates. Every failed check remains a
failure. The requested compliant alternatives remain unfinished. Their failed
implementation does not establish an error in the brief. The supplied lane-only
logs cannot give exact lift positions.


## Sceptical review rerun

VERIFIED (`review_comparison.json`, `review_tests.json`): 19 pytest cases pass;
126 isolated trials, all thirty TODAY demand cases, five city loads, fifteen
route mornings against four drawings and four patch reconstructions rerun.
The review was interrupted after twelve completed demand cases; continuation
checked commands, input fingerprints and demand counts before retaining those
twelve and executing the remaining eighteen.

The recorder formerly lost later local stops after a car's first remote stop.
Seven Sambuu histories change; three cases gain five local car instances in
total (60 to 63, 54 to 55, and 60 to 61). All other demand observations repeat
exactly. Source fingerprints, inventory, drawing findings, translations and
isolated CSV fingerprints repeat. Insertion waits of at least 300 s are now
counted: ranges 0–1,652 for Sambuu and 0–636 for Zaluu. Regression tests cover
later local stops, time gaps, duplicate trip output and changed resume inputs.

The ROOM rectangles are not proved to be a minimum envelope containing all
approaches. The JOINED trials are failed implementations, not impossibility
proofs. No supplied-brief error has been established. TASK points 2–4 remain
partly unfulfilled; `REVIEW.md` lists each requirement and its evidence or gap.
