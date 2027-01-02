# Lights that reports name but our map lacks

> **Chief engineer's summary (2 January 2027).** SOFTWARE TEST only: no car-by-car simulation has passed an exam, and
> every light timing here is ASSUMED. The real timings are UNKNOWN.
>
> **Round 1 (700 runs, day 20): CANNOT TELL.** All light programmes were "rejected", but the same rule also rejects
> an UNCHANGED map run with another random number: R16 98 %, R28 44 %, R40 100 %, R43 81 % of pairs
> (`evidence/null_round1.json`). Read "REJECTED" and "WITHHELD" in RESULTS.md and below as "cannot tell".
>
> **Round 2 (128 runs, 16 unused mornings, rule fixed first in PLAN2.md, control passed at both places).**
> Numbers are averages per morning, lowest to highest in brackets.
>
> | Place and programme | Verdict | Overlaps | Delay on the road, s per car | Lifted cars |
> |---|---|---|---|---|
> | R16, no light | | 85 (52-120) | 39 (36-42) | 0 (0-0) |
> | R16, left turns give way | NO EXTRA FAULT SHOWN | 83 (53-120) | 43 (40-54) | 0.1 (0-1) |
> | R16, left turns have their own green | SHOWN FAULT | 114 (69-216) | 171 (65-410) | 42 (0-165) |
> | R43 Хайлааст, no light | | 16 (7-25) | 30 (21-42) | 2.6 (0-7) |
> | R43, left turns give way | SHOWN FAULT | 28 (20-40) | 30 (24-35) | 0 (0-0) |
> | R43, left turns have their own green | SHOWN FAULT | 42 (19-70) | 144 (101-199) | 15 (7-25) |
>
> A "lifted" car stood for 300 s and was moved on by the program. In the "own green" cases cars also wait outside
> the cut-out (average 10 s at R16, 16 s at R43; otherwise under 1 s), and up to 84 never get in at R16.
>
> - **R16** may enter a PROVISIONAL experimental map with "left turns give way". This is no proof of safety: these
>   mornings can only show a rise of about 4 collisions or 16 overlaps per morning.
> - **R43** stays out. The fixed rule found a fault and is not bent afterwards. In one morning that I repeated, all
>   extra overlaps are cars of opposite directions that our map draws on top of each other, none in the crossing with
>   the light. PLAN3.md fixes a corrected definition before its data exist. It runs once, after comparison 1 is judged.
> - **What depends on the unknown timing:** nearly everything about delay. With the same cars, an own green for left
>   turns makes the delay about four to five times as long. So no delay from these lights may be quoted as a result.
>   Delay did not choose the programme: "give way" was the base programme in PLAN.md before any run.
> - **R28 and R40** stay out because we do not know which crossing the reports mean.
>
> **Round 4, R43 only (20 unused mornings, rule fixed first in PLAN4.md, run once, 2 January 2027): R43 MAY ENTER a provisional map, with the repair.**
> Round 3 had found no fault by its own limit, but 9 identical collisions in 5 mornings: an oncoming car changed lane inside the 63 m long crossing.
> The repair forbids lane changes inside that one crossing (ASSUMED that drivers keep their lane there).
>
> | R43, per morning | Collisions in all 20 mornings | Overlaps | Delay on the road, s per car | Lifted cars |
> |---|---|---|---|---|
> | no light | 0 | 0 | 30 (22-51) | 0.8 (0-3) |
> | left turns give way | 3 | 0 | 27 (25-31) | 0 (0-0) |
> | left turns give way, with the repair | 0 | 0 | 27 (25-31) | 0 (0-0) |
>
> Verdict: NO EXTRA FAULT SHOWN, and 0 collisions (the plan allowed 1). This does not prove that the light is safe or that its timing is right: the timing stays ASSUMED and the place of the light INFERRED.
> The delays are no result about the city. Evidence: `evidence/round4_summary.json`, `evidence/round4.json.gz`. (PLAN4.md says it was written at 11:55 UTC; the saved commit `a85196c` shows 11:44 UTC.)
>
> **Provisional map v25y with the R16 light (2 January 2027).** Built from v25x with
> `review_map.py --site R16 --kind rule --base v25x`; content SHA-256 `6aee6bc0e0ec3fab0e35cff7bc8d5879b063d341901e9c908ea6fbddea140c2a`.
> A separate line-by-line comparison shows 14 changed lines (one crossing type, 13 movements) and 8 new ones (the light).
> Breakage check: ONE city morning (D_s42, day 20, 26,352 cars) with and without the light. All cars entered, 26,348 finished in both,
> no collision at R16. Delay on the road 112 s without and 119 s with the light, lifted cars 0 and 33: one pair CANNOT TELL better or worse
> (earlier mornings with these trips, no light: 2 to 91 lifted cars). No lifted car is nearer than 1.2 km to the light. 18 are at Peace Avenue / Чингисийн өргөн чөлөө, where
> the same morning on v25p, without the light, already lifted 13.
>
> **Known fault of the round-1 recorder:** a car that passed two watched crossings in a row was counted only at the
> second. The program is repaired (`service_test.py`). I stopped the repeat of all 700 runs: collisions and overlaps
> do not depend on it, and round 2 uses the repaired recorder. Round-1 "never discharged" flags (six, all at R28) are void.
>
> **How common is the drawing fault?** (`stacked_city.py MAP`, SOFTWARE check of the drawing only.) On v25p 9.4 km of 11,541 km
> of lanes lie closer than a car's width (1.8 m) to a lane of the opposite direction: 0.08 %. The longest named case is
> Чингэлтэйн өргөн чөлөө (1.9 km), then Товчооны зам (0.8 km). Such cars do not influence each other in the simulation,
> but in the app they seem to drive through each other. Not repaired yet.
>
> **Checked by me:** the light maps differ from the no-light maps only in the crossing type, the lamp numbers of its
> movements and the added timing. Files: `round2.py` (program and verdict; `python3 round2.py judge` repeats the
> verdict from the kept data), `null_round1.py`, `test_round2.py`, `evidence/round2.json.gz`, `evidence/round2_summary.json`.

The rest of this page is the developer lane's description of round 1.

Every simulation here is a SOFTWARE TEST. No simulation has passed an exam.
REPORTED means the supplied traffic control centre extract names a light.
MAPPED (OpenStreetMap) means a supplied map claim. VERIFIED means a named file
or command was checked. ASSUMED means a modelling choice. Real programmes,
present operation and unsourced street facts remain UNKNOWN. Another engineer
must review this experiment. Read PLAN.md before running anything.

VERIFIED (../../DECISIONS.md): N uses building trip ends, the experimental
track; D uses main-road ends, the development reference. Keep them separate.
The number after s is the learning seed. Each local comparison uses learned
day 20 and five SUMO seeds (source seed plus 0–4). These are five random draws
for the same learned morning, not independent mornings. The brief did not
specify a local day, so day 20 was fixed before simulation.

A crossing can contain several map junctions. An approach is a road entering
it; a movement is a lane-to-lane path. A controller repeats a cycle of phases.
`G` means priority green, `g` green with giving way, `y` yellow and `r` red.
Clearing time lets moving cars leave; blocked exits still need observation.
A fingerprint (SHA-256) identifies file content. Byte identity means identical
unpacked XML text, including order and whitespace; gzip packing can differ.
A cut-out keeps local roads with open ends. Its entrances can create queues
absent from the city. Always separate waiting to enter (departDelay) from
delay on the road (timeLoss). Unfinished eventual delay remains UNKNOWN.

MAPPED (evidence/places.csv): every named-street node within 250 m of either
supplied landmark is listed, including continuations and ramps. Coordinates,
each directional road's lanes/class, distances and exclusion reasons are kept.
Graph neighbour counts differ from physical arms; outward road bearings are
MAPPED and the 25-degree physical-arm groups are ASSUMED. R16 retains the
supplied sure match at the joined named crossing. R28 and R40 remain ambiguous:
unnamed residential crossings cannot be excluded by preferring a named road.
All alternatives are prepared; neither place enters v25y without local help.
R40's supplied landmark is a named bus station (places.json node 3901498601),
not a hospital building survey. R43's location is inferred and its light highly
probable (REPORTED, ../../DECISIONS.md). The reports date from 2022–2025;
they do not establish operation today. No place is selected by traffic results.

VERIFIED (evidence/base.json): v25x reproduces the published unpacked hash.
Its recipe is provisional drawing repairs 8 and 10. The brief's split_crossings
reference does not belong to that hash recipe; no joins are silently added.
base_equivalence.json checks that none of those drawing edits reaches a kept
cut-out. The strict patch changes junction type and connection lamp references,
adds the controller, and preserves every other byte. city_proofs.json checks
these disjoint components on both full bases. Zero-trip compositions of all
place alternatives prove edits; they are not admitted demand maps.

ASSUMED programmes: nearest mapped nominal cycle, lane-weighted integer greens,
existing yielding rules and computed clearing, with a separate-left sensitivity.
See PLAN.md for the complete pre-run rule. The referenced patch actually fixes
yellow at 4 s, contrary to the brief's wording; our declared speed screen keeps
that floor. A programme that cannot fit the cycle is rejected, not retimed
using traffic. R40's two offset primary-road arms share one controller.
VERIFIED geometry: no road directly connects the two parts and their expanded
internal-path bounds are disjoint; there is no new intermediate red gate.
Real lamp positions and timings remain UNKNOWN.

VERIFIED setup correction (evidence/development_failures.json): two retained
roads can meet at an outer dead-end with no retained turn. Split the visit
there and retain both fragments and recorded arrivals. Nothing is discarded.
All single-road visits remain. Unknown, unreached boundaries are counted rather
than scheduled by guesswork. Original city schedules are never reduced.
The original recorder's 23 completed runs and one failed setup are archived in
work/retired_recorder and excluded from corrected comparisons. The corrected
recorder includes 300 s diagnostic lifts in long stops at the last observed
lane, explicitly retained in lift_lanes. Recovered long stops are counted too.

The original isolated-path check is copied from short_links with tripinfo
output added. Per-path rows split entrance and road delay. Zero-trip load and
clock checks contain no cars, so both delay sums are zero. Some incoming-lane/
exit-road pairs have several exit lanes. COVERAGE.md fixes a supplement that
requests and verifies each exact lane path, with a finer step and fixed lane
only for that single-car test. It never changes demand-run behaviour.
The existing rectangle and swept-overlap checker is used unchanged. New recorded
stream-pair overlaps, including lane-change clips, conservatively withhold
admission. Swept-only estimates stay separate. A known new collision/overlap or
zero-discharge queued movement rejects; unknown context is INCONCLUSIVE.
Delay, queues, lifts or long stops alone never reject or select a programme.

Run from the repository root, sequentially, with no network or installation:

```sh
export PYTHONDONTWRITEBYTECODE=1
python3 city/micro/network/add_lights/places.py
python3 city/micro/network/add_lights/base.py
python3 city/micro/network/add_lights/prepare.py
python3 city/micro/network/add_lights/arms.py
python3 city/micro/network/add_lights/patch.py
sh city/micro/network/add_lights/build.sh
python3 city/micro/network/add_lights/gates.py
python3 city/micro/network/add_lights/demand.py
python3 city/micro/network/add_lights/boundaries.py
python3 city/micro/network/add_lights/city_proof.py
python3 city/micro/network/add_lights/base_equivalence.py
python3 city/micro/network/add_lights/runner.py
sh city/micro/network/add_lights/build.sh paths
python3 city/micro/network/add_lights/paths.py
python3 city/micro/network/add_lights/analyse.py
python3 city/micro/network/add_lights/city.py
python3 city/micro/network/add_lights/verify.py
python3 city/micro/network/add_lights/summarise.py
python3 city/micro/network/add_lights/handover.py
python3 -m pytest -q -p no:cacheprovider --basetemp city/micro/network/add_lights/work/pytest city/micro/network/add_lights
```

DATA_ROOT can name the authorised source root; the default is the current
account's data directory. Build uses the installed SUMO library, without a
network socket. Unit tests use small kept cut-outs, no external data and no
simulators. They can run while the authorised external comparison continues.

Each simulation checks free -m for 4000 MB available and waits if memory is low.
It uses one thread and a 1190-second limit. A lock prevents overlapping runs
from this folder. Never run commands concurrently or stop another owner's work.
Each completed result is saved atomically with input/code fingerprints; only
exact matches resume. Interrupted results are rerun; completed ones persist.
Changed fingerprints stop the resume rather than mixing experiments.

work/ contains generated maps, schedules, compact raw results and temporary
outputs, below 400 MB, ignored by Git. Large traces are deleted only after a
compact result is saved. No source data is deleted. evidence/ stays below 2 MB.
Compressed tables retain every local result, separate entrance/road delays,
unfinished/never-entered cars, approach queues, long stops and safety findings.
`gzip -dc FILE` prints a compressed text table. summarise.py writes RESULTS.md
with five-seed minimum/maximum ranges, not independent-morning statistics.

city.py records zero city demand runs if nothing is admitted. Otherwise it
allows only the four specified 30% pairs, counting attempts before starting:
a stopped attempt may leave the stage incomplete rather than exceed eight.
Four pairs can check breakage only; they cannot show improvement or worsening.
verify.py audits inputs, code, coverage, gates and storage without simulation.
Handover requires that successful audit and complete comparisons. Every added
light is labelled PROVISIONAL, with place certainty and "timing UNKNOWN".
Full demand and a street exam remain untested. A no-light v25y adds nothing.

One complete-base candidate can be recreated separately for review:

```sh
python3 city/micro/network/add_lights/review_map.py --site R16 --kind rule --base v25p --output city/micro/network/add_lights/work/review_R16.net.xml.gz
```

Use --base v25x for the same patch on the reproduced base. The sidecar says
PROVISIONAL REVIEW ONLY; this command cannot grant admission. Existing review
or handover outputs are never overwritten; choose a new output path to repeat.

The kept table's road-delay upper bound within the horizon is derived after
simulation from the saved scheduled times and lift IDs. For lifted cars it
conservatively adds each full scheduled-to-horizon window and caps the sum by
all scheduled windows. This covers missing lift time without pretending to
know a counterfactual trip. The raw recorder's pre-lift road bound is not used
for a run with lifts. bounds.py and analyse.py are fingerprinted separately;
no simulation or measured delay is changed. Eventual delay stays UNKNOWN for
unfinished or lifted visits. These bounds never select or reject a light.

boundaries.py writes the retained entrance lengths and visit counts, separated
by original starts and truncated boundaries, including single-road fragments.
Short entrances are listed rather than lengthened. boundary_unknowns.json
keeps all unavailable learned boundary arrivals explicit. These diagnostics
cannot establish city delay or turn a measuring artefact into a traffic claim.

If completed city checks flag new collision locations, the handover conservatively
withholds the whole locally admitted set for review and writes the unchanged
base. It does not pick a favourable subset or infer causality from four pairs.
An incomplete city stage still blocks handover.

A city trip can enter a cut-out more than once; each entry is a separate
modelled visit. Delays are per scheduled visit. Long-stop tables also count
unique original car IDs, so a returning car can be counted once across visits.

A left-turn alternative can have the same phases as the rule where the mapped
movements contain no separate left-turn stage; the results mark this explicitly.
The lifts column counts distinct modelled visits with a diagnostic lift, not
the total number of lift events. Other offset R40 minor accesses cannot be
paired into physical crossings from these sources alone; their separate-node
cases remain candidates for local review, not whole-crossing street plans.

The conditional city smoke tests observe all active cars for continuous-stop
counts. Their unused position stream goes to the discard device, so they keep
no city trajectory file. Collision output, trip accounting, queues and compact
stop/lift records are retained. This prevents gaps from joining two separate
stops and keeps storage bounded; it does not alter simulation behaviour.

VERIFIED terms (../../checks/overlaps.py): an overlap compares rectangular car
footprints. A swept estimate samples movement between recorded seconds. A clip
is an overlap within three seconds of a lane change (ASSUMED classification),
not proof that the contact is harmless. A stream names an incoming road and
exit road; stream-pair comparisons group observations by those road movements.
