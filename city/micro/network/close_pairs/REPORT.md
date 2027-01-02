# Close crossings review — PARTIAL brief; SOFTWARE TEST only

VERIFIED (executed commands and evidence below): code and evidence are in city/micro/network/close_pairs/.
No simulation here has passed an exam. Physical crossings and traffic in Ulaanbaatar remain UNKNOWN.
This root report is the explicit reporting exception in AGENTS.md; every other folder is unchanged.

VERIFIED (inventory.json): 2,100 pairs, matching the brief; 1,218 have a lane under 1 m.
They form 1,571 groups, including 295 chains. All 87,841 source vehicle IDs are unique.
VERIFIED coverage: every directed length, road/lane field, control, modelled use, group way through,
lane-path count, and split_crossings/short_links membership is recorded in the compressed tables.
MAPPED centres are OpenStreetMap proxies through v25p, including imported/merged model nodes.
ASSUMED geometry: 5 m car + 2.5 m gap, default 3.2 m lanes, and estimated outside-group widths.
Categories: 578 possible joins, 17 lights/list-only, 959 smaller-outline proposals, 17 unclear.
Actual widths, kerbs, stop lines, physical priority and crossing identity remain UNKNOWN.
VERIFIED count diagnostic: 160 pairs exceed 100 users counting either direction; short-only gives
158 with >100 and 159 with >=100. The earlier convention is UNKNOWN; sampling was not changed.
VERIFIED published v25x recipe: repairs 8 and 10 overlap no inventory crossing/incident arm.
Actual v25x bytes were unavailable and were not reconstructed. The signalized slip lane stays list-only.

VERIFIED built files: inventory.py/model.py; copied join_pair.py plus join_groups.py;
permissions.py/priority.py; move_trips.py/publish.py; prepare.py/screen.py/control.py/process.py;
evaluate.py/finish_runs.py/audit.py; two test files, PLAN.md, README.md, REVIEW.md and evidence/.
The batch tool draws many groups in one changed converter call plus one unchanged warning control.
It checks lane/street and vehicle-class ways, existing turns, priority and who-yields relations,
road fields, fixed far/interior points, length versus endpoint shifts, warnings and isolated cars.
Unknown stop/zipper/internal-priority constructions refuse. No turn is banned or rerouted.
The separate sparse publisher checks exact source text/fingerprints and refuses overlapping edits.
Automatic/supplied cut-outs, two joined groups and loading their composed map pass tiny native tests.
No city map was built. No certification of all 578 geometry candidates is delivered.

VERIFIED (gates.json): all twelve fixed sampled groups are REFUSED: seven outline proposals, one
light, one unclear, and three joins failing a new warning, lost priority, or an added lane path.
VERIFIED named control: exactly the same 12 street ways and lane endpoints; all 12 paths drive alone
without warnings/collisions. It still refuses: residential 1000000016671 -> 1000000016675 loses priority.
Its request response changes 000000 -> 000000100010: zero yielding obligations become two.
The prewritten all-priority-path gate is stricter than checking only a main road; it was not loosened.
VERIFIED rejected-control translation: 1,151 trips, identical IDs/departures, zero lost, 53 changed
routes and 23 projected ends with recorded distances. This inspection drawing is not accepted.

VERIFIED exact command/output excerpts; commands used PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1:
```
python3 city/micro/network/close_pairs/inventory.py
Selected: g0788:c_outline, g0296:c_outline, g0586:c_outline, g0417:c_outline, g1455:c_outline, g1566:b_light, g1543:a_possible, g1216:a_possible, g1254:d_unclear, g0281:c_outline, g1524:c_outline, g1535:a_possible
timeout 1200 python3 city/micro/network/close_pairs/prepare.py
Positive control gate: REFUSED
timeout 1200 python3 city/micro/network/close_pairs/screen.py
g1216 REFUSED old priority path now gives way: [('1000000045132#0', '1000000045129', '0', '0')]
python3 -m pytest -q -p no:cacheprovider --basetemp city/micro/network/close_pairs/.work/pytest city/micro/network/close_pairs
29 passed in 3.97s
timeout 1200 python3 city/micro/network/close_pairs/control.py
Positive control: 12 ways; 12 of 12 isolated paths passed; accepted=False; old priority path now gives way: [('1000000016671', '1000000016675', '0', '0')]
Trip translation: 1151 vehicles; 0 lost; 23 moved ends; 53 changed routes; inspection only
python3 city/micro/network/close_pairs/finish_runs.py
Saved 480 completed runs
python3 city/micro/network/close_pairs/audit.py
Audit: 480 runs; 3033280 scheduled visit instances; all totals match
Resources: 10842 MB minimum available; 66.005 s maximum native runtime
Storage before audit output: 57819002 own bytes; 679371 evidence bytes
```
VERIFIED failures corrected: the first two converter attempts misattributed batch warnings to all
groups; final attribution is per group. The first audit failed on a version-header parser; fixed
and rerun completely. Neither failure produced an accepted map or changed a simulation input.

VERIFIED SOFTWARE TEST baselines (evaluation.json, independently checked by audit.json). Each row
has 40 seeds and the listed visits per seed. Delay columns are means per scheduled visit, seconds.
Unfinished values are lower bounds; never-entered future road delay is UNKNOWN.

| Group | Visits | Unfinished runs /40 | Collisions | Waiting to enter | Delay on road so far |
| --- | ---: | ---: | ---: | ---: | ---: |
| g0788 | 2434 | 0 | 0 | 167.8 | 208.8 |
| g0296 | 5155 | 40 | 8 | 667.2 | 295.4 |
| g0586 | 1852 | 0 | 80 | 0.6 | 6.1 |
| g0417 | 10263 | 40 | 275 | 2700.3 | 361.3 |
| g1455 | 701 | 0 | 0 | 0.7 | 9.4 |
| g1566 | 12655 | 40 | 193 | 1998.9 | 231.8 |
| g1543 | 4601 | 40 | 566 | 797.8 | 292.1 |
| g1216 | 8862 | 40 | 4254 | 1593.3 | 218.0 |
| g1254 | 9212 | 40 | 607 | 2635.3 | 214.4 |
| g0281 | 6672 | 36 | 15 | 378.6 | 167.3 |
| g1524 | 7848 | 40 | 983 | 1670.9 | 185.5 |
| g1535 | 5577 | 40 | 67 | 2804.6 | 415.9 |

VERIFIED totals: 480 baseline runs, 3,033,280 scheduled visit instances, 356 unfinished runs and
7,048 collision events. Collision lane/position/type/seed tables are in collision_places.csv.gz.
An unfinished run is a lock-up SCREEN, not proof of circular mutual waiting or a pair cause.
No accepted after drawing exists: all forty-pair performance comparisons are NOT DONE.
There is no improvement, null-effect or real-city verdict. Many delays are dominated by entrances.

VERIFIED audit: every schedule, car archive, count, delay total, group summary, collision sum and
recorded option matches. Baseline argv/input/code fingerprints are kept in commands.json.gz.
Queried engine: Eclipse SUMO sumo 1.29.0; binary fingerprint is in audit.json.
Runs were serial, one thread, with fresh free -m checks and 1200 s native timeouts. Minimum recorded
pre-run available memory was 10,842 MB; longest baseline run 66.005 s. Files are about 58 MB;
evidence is about 0.68 MB, within 400 MB/1.5 MB. Finished runs save immediately and resume was exercised
across 900 s batches. Actual power-cut recovery was not forced; damaged caches refuse.

REPORTED prior source: short_links/RESULTS.md. Its storage/outline distinction and lane/priority
checks are used; signals here are list-only, and the sample was frozen without outcome selection.
No brief error is proved: the main count matches; 159 has an inclusive-threshold explanation.
Unfinished: no fully gated real-map join, no paired after results, no physical validation and no
certification of the full candidate list. Constructor failures do not prove joining impossible.
.git is read only by instruction. No commit/push was attempted; the runner owns the local commit.


VERIFIED sceptical review: fixed departPos=max conversion, rejected non-finite/out-of-lane
positions and duplicate group IDs; 29 pytest cases pass. New chain fixtures first failed:
kept the geometry rule, corrected their expected refusal, and added a three-node graft test.
A native accepted chain remains unproved. TASK 2 is a heuristic, TASK 3 only partly demonstrated,
TASK 5 lacks 480 after runs, and TASK 6 lacks an accepted control. Our extra priority restriction
is not a brief error. REVIEW.md maps every requirement and remaining gap.
Replay (stopped by our own token limit at 326 of 480 runs, groups g0788 to part of g1254): no differences. The other 154 were not replayed.
