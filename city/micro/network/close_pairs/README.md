# Crossings drawn too close together: summary by the chief engineer (2 January 2027)
SOFTWARE TEST. Our car-by-car simulation has passed no exam (`city/results/exam.txt` belongs to the static model only).

**Problem.** In our map 2,100 pairs of crossings have less than 5 m of street between them. A car of 5 m does not fit there, so it waits inside a crossing and can block it.
**Idea.** Draw such a pair as ONE crossing. By geometry alone 578 of the 1,571 groups might be one crossing (ASSUMED limits, see `PLAN.md`).
**Result.** None of 12 groups chosen by a fixed random seed passed all safety checks. Three could be drawn as one crossing, but then a street lost its right of way
in one, a new lane movement appeared in another, and a third brought a new SUMO warning. The other nine were not fit for joining (seven should get a smaller
crossing outline instead, one has lights, one is unclear). The known pair in the south-west of the Zaisan ring is refused too: a street there would lose its right of way.
**Decision.** No automatic repair of the whole city. The checks stay as strict as they were written. Nothing in any map was changed.
**What is useful:** the list of all pairs (`evidence/pairs.csv.gz`), and the checks, which a later repair of a single crossing can use.
**What would help:** who has right of way at the south-west crossing of the Zaisan ring (47.8799 N, 106.9092 E). With that known, this one pair can be drawn by hand.

There is no before-and-after comparison, because no new drawing was accepted. The delays in `evidence/evaluation.json` are for the unchanged map in small cut-outs and are
mostly waiting at the edge of the cut-out: do not read them as traffic.

**Checked by the chief engineer:** 29 tests rerun; the 2,100 pairs counted again with a separate program. The developer's second run of its own tests covered 326 of 480 runs, all equal.
What is missing is listed in `REVIEW.md`.

---

# Close crossings

SOFTWARE TEST only. No simulation here has passed an exam. Real street
conditions remain UNKNOWN. Read PLAN.md before running comparisons.

This folder inventories neighbouring crossings and screens geometry before
trying a drawing change. VERIFIED means checked against the named file;
MAPPED means OpenStreetMap geometry, not a street survey; REPORTED means a
supplied report; ASSUMED means a modelling choice. All thresholds in PLAN.md
are ASSUMED. No traffic outcome chooses a group or drawing.

A crossing is a junction. A directed edge is one direction of street. A lane
is one line of cars. Internal paths lie inside the crossing outline. A way
through is an incoming/outgoing street pair; lane paths also specify the
entry and exit lanes. A lock-up in this study means not all scheduled cars
finished by the fixed end; it is a screening count, not proof of a circle of
cars blocking each other. A seed fixes random choices. A paired seed uses
the same number on both drawings. A cut-out removes the surrounding map;
its entrances can distort waiting time. Waiting to enter (departDelay) and
delay on the road (timeLoss) must be reported separately.


VERIFIED (evidence/inventory.json): 2,100 pairs form 1,571 groups, including
295 chains. Under the ASSUMED geometry screen there are 578 possible joins,
17 signalized groups, 959 outline proposals and 17 unclear groups. A possible
join is not a physically verified crossing or an accepted repair.

VERIFIED (evidence/gates.json): all twelve sampled groups are refused. Seven
need outline review, one has lights, one is unclear, and the three geometry
candidates fail warning, priority or lane-path gates. The positive-control
inspection drawing has the same twelve street ways and all twelve drive
alone without warnings/collisions (evidence/control.json). It still fails the
predeclared priority gate: a formerly priority lane path gives way. No fully
gated real-map group or new city map is supplied. The owner decides what enters a map.

The published v25x recipe is read only: junction_repair/provisional_v25p.json,
places 8 and 10. VERIFIED ledger comparison finds no crossing or incident-arm
overlap with this inventory. Actual v25x bytes remain UNKNOWN. No map is rebuilt.
The named slip lane is list-only; no turn is banned, removed or rerouted.

From the repository root, with the supplied data directory:

```sh
export DATA="$HOME/data"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 city/micro/network/close_pairs/inventory.py
timeout 1200 python3 city/micro/network/close_pairs/prepare.py
timeout 1200 python3 city/micro/network/close_pairs/control.py
timeout 1200 python3 city/micro/network/close_pairs/evaluate.py
python3 -m pytest -q -p no:cacheprovider --basetemp city/micro/network/close_pairs/.work/pytest city/micro/network/close_pairs
```

The evaluation command exits 75 after a 900 s batch; run the same command
again until it exits 0. Each SUMO process has its own 1200 s timeout, one
thread and a fresh 4000 MB available-memory check. Finished run records save
immediately; resume checks map, routes, measuring code, plan, selection and
per-car archive fingerprints. Never change these during an unfinished batch.
A failed process writes failure.json and stops; it is not counted as a completed
morning. A missing or changed input refuses reuse. No network or installation
is required. Tests use tiny made-up files and need no supplied city data.

prepare.py calls one_way/cut_area.py for each 300 m square, keeping whole
intersecting edges and every contiguous source-route visit. Routes are frozen;
there is no new route search. Original IDs and departures stay in the visit
ledger; separate repeat visits receive suffixes. Entry times outside the
original trip origin use ASSUMED upstream length/speed, omitting internal
crossing time and outside queues. This is a boundary approximation.

VERIFIED SOFTWARE TEST accounting: all runs keep the whole extracted demand,
including one-edge and repeated visits. The fixed end is the latest scheduled
entry plus 1800 s. "Waiting to enter" is departDelay; "delay on the road" is
timeLoss. Both include unfinished cars as lower bounds. A car never inserted
has only its waiting so far recorded; its road delay so far is zero and its
future road delay UNKNOWN. Unfinished runs are a lock-up SCREEN; they do not
prove cars are mutually blocking in a circle. Collision places retain SUMO's
lane ID and position along that lane; an unrecorded victim location stays UNKNOWN.
Refused groups have forty baseline runs and no accepted after drawing, so no
paired performance claim is possible. This missing comparison is explicit.

The starting pair helper is copied into join_pair.py; the original file stays
untouched. join_groups.py extends its sparse text graft and composes lane paths
through chains. It draws disconnected groups together in one converter run
(and one unchanged converter run for warning comparison). Vehicle permissions compose across every old lane and internal path. Main
priority and all pre-existing priority paths must survive. All retained street/lane fields
except the group endpoint and shape/length stay equal. Far endpoints and
intermediate road points retain their original text coordinates; a length change in either direction
must not exceed the endpoint shift plus rounding tolerance. Any failed check
refuses a group. A new converter conflict warning is a refusal, not an excuse
to widen a street. Explicit node priority declarations prevent ambiguous type
inference; they do not waive the source priority gate.

move_trips.py translates assigned inline routes and trip endpoints, retaining
IDs, departures and count. It removes only vanished pieces from a route; it
does not search for another route. A trip entirely on vanished pieces needs
a legal outward continuation or refuses. Numeric endpoints project to their
nearest position on the retained lane; the ledger records every moved end
and its distance. Unspecified lanes use an ASSUMED lane-0 reference. Unsupported
symbolic endpoints, stops, named route references and disconnected translations
refuse rather than losing a trip. Synthetic tests exercise those refusals.

publish.py is a separately invoked text patch merger for an explicitly supplied
source/target and already gated local maps. It checks fingerprints and exact
source element text, refuses overlapping edits, and retains every unrelated
byte. Its tiny synthetic test passes; it has NOT been used to build a city map.
The compatibility join_pair.py entry also uses the gates. join_groups.py accepts
a JSON list or {"groups": [...]} with id and nodes; gzip input is supported.
An optional source field supplies each local cut-out. Without it, the tool
extracts local probe maps from its combined drawing cut-out. The fixed study
supplies its original 300 m cut-outs, so this convenience mode does not change
any evaluation area or schedule. All inventory
candidates have not been converted or certified; only the fixed sample and
positive control were screened in this round.

VERIFIED source files: model.py reads fields; permissions.py composes vehicle classes;
priority.py preserves the source who-yields-to-whom relations; inventory.py makes the tables;
prepare.py extracts fixed demand; screen.py repeats the combined static screen;
control.py drives the named control alone; process.py bounds subprocesses;
evaluate.py records/resumes runs; test_safety.py checks the failure gates.
Temporary files live only in .work/. Evidence is described in evidence/README.md.
The root [REPORT.md](../../../../REPORT.md) records actual commands, outcomes and remaining work.

Earlier study: use short_links/RESULTS.md's distinction between mapped centre
distance, drawn lane length and actual storage, and its warning that street
reachability alone misses lane/priority faults. Unlike its signalized JOINED
trials, this tool never joins lights or composes signal programmes. Selection
uses a fixed random sample, with no replacement after a refusal. The 7.5 m
storage rule and default 3.2 m width are ASSUMED, not street evidence. There
is no claim that an outline proposal is the smallest possible real crossing.

ASSUMED isolated-car probe: length 5 m, gap 2.5 m, seed 42, end 600 s,
start up to 15 m before the crossing, and no lane changing. These settings
force the requested lane path for a software feasibility check. They are
not settings for the demand runs or a traffic-flow repair. Every new lane
connection must finish with its specified entry and exit lane and no warning.

finish_runs.py runs successive bounded evaluation batches automatically; it
stops on any exit other than the documented checkpoint code. Use it in place
of manually repeating evaluate.py. It resumes the same records and fixed seeds.

VERIFIED (evidence/control.json): the refused control's 1,151 local trips
translate with unchanged IDs/departures and zero loss; 23 moved ends have
recorded distances. evidence/control_priority.json records its source and
rejected request rows: zero yielding obligations become two. REVIEW.md maps
each brief item to evidence and identifies the unperformed paired comparisons.

After finish_runs.py completes, audit.py checks every saved run against its
visit ledger and per-car archive. It recomputes the two delay totals separately,
checks collisions sum by place, and checks recorded memory, time and options.
It refuses a missing run or changed schedule. Run it with the same environment:

```sh
python3 city/micro/network/close_pairs/audit.py
```

A fingerprint is a SHA256 checksum: a short file identity that changes if the
file's bytes change. A graft copies checked local map elements into a larger
map. A converter is SUMO's netconvert programme, which draws junction paths.
XML and JSON are text formats with named fields; gzip compresses text without
losing it. A stop line is where a car waits before entering the crossing.
Priority describes which conflicting movement gives way. A road class is its
map category, such as residential or tertiary; a lane's permissions list the
vehicle classes, such as passenger cars, that may use it.

Priority state letters alone do not describe every priority relation. priority.py
also follows source paths through each old junction's request table (the table
saying which path yields to which other path). A relative-priority inversion
refuses even when both movements keep the same minor state letter. An internal
priority record that cannot be resolved refuses with its lane ID. Permissions
likewise compose across the vanished road: a bus restriction there cannot
silently disappear just because the two outer roads both allow buses.

Capability example, NOT EXECUTED in this study: inventory groups can be supplied
directly for local review drawings. The command creates bounded local probe
maps, not a new city map; the separate publisher remains an explicit step.
Use the same serial-process resource rules as for the fixed study.

```sh
python3 city/micro/network/close_pairs/join_groups.py "$DATA/v25p/working.net.xml.gz" city/micro/network/close_pairs/evidence/groups.json.gz city/micro/network/close_pairs/.work/all_groups_review
```

For a chain, the geometry screen estimates width from streets outside the
whole group. The pair table lists both pair-local widths and those group
widths; only the latter define group_clearance_m and the group screen. A
missing outside width is UNKNOWN, not a reason to invent more road space.

The drawing constructor supports priority and right-before-left nodes. Other
control types, including stop and zipper rules, refuse pending their own
construction; they are not silently replaced by ordinary priority rules.

VERIFIED (pair-table diagnostic): counting only short directions gives 158
pairs with more than 100 users, and 159 with at least 100. One pair has exactly
100. Counting either direction gives 160 above 100. This explains how the
reported 159 can be obtained, but the earlier counting convention remains
UNKNOWN. The frozen sample still uses the originally declared strict group
cutoff and counts every direction in a group.


VERIFIED final checks (evaluation.json, audit.json and the executed pytest command):
480 baseline runs, forty per area, cover 3,033,280 scheduled visit instances.
There are 356 unfinished-run screens and 7,048 recorded collision events.
Every schedule, car archive, delay total, summary and collision sum reconciles.
All 24 pytest cases pass, including automatic/supplied cuts, two groups drawn
together and loading the composed tiny review map. These are SOFTWARE TESTS;
none is a traffic exam. The root report gives both delay columns and all failures.
No accepted after drawing exists, so paired performance comparisons remain NOT DONE.


Sceptical review: numeric endpoint conversion now preserves departPos=max and
refuses non-finite/out-of-lane values. Duplicate group names refuse before
output creation. Added native three-node-chain refusal coverage and a pure
three-node graft check; the accepted native fixtures still use pairs. The
current review suite has 29 passing tests. The original complete-safe-join
objective remains PARTIAL: no accepted real join or paired after comparison.
The all-priority-path criterion was our additional conservative restriction.

Use screen.py --folder NAME for a fresh signed static stage after code changes;
use control.py --tag NAME for fresh isolated/translation records. The current
defaults refer to the review stage. Frozen measuring code/PLAN.md is unchanged.
replay.py reruns all 480 baseline tests separately, checks per-car equality,
counts, warnings and collision places, and saves each result immediately.
REVIEW_PLAN.md records its pass rule before replay. Results/checkpoints are in
evidence/replay_review.json; do not confuse cache validation with fresh replay.
