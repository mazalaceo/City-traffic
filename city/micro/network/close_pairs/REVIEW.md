# Review checklist

Every result is a SOFTWARE TEST. No simulation has passed an exam. The owner,
not this tool, decides what enters a city map. Numerical geometry choices are
ASSUMED; projected centres are MAPPED (OpenStreetMap through v25p); file checks
and the measurements below are VERIFIED against the named evidence.

| Brief item | Delivered evidence and limit |
| --- | --- |
| 1: exhaustive pairs and chains | inventory.json, pairs.csv.gz, groups.json.gz: 2,100 pairs, 1,571 groups, 295 chains; source fingerprints retained. All directed lengths, lane fields, classes, controls and source vehicle counts are included. |
| 1: ways and previous studies | Complete group street ways and lane-path counts; split_crossings and short_links overlap in the pair table. The published v25x repair ledger has no overlap. Actual v25x bytes remain UNKNOWN. |
| 2: rule before vehicles | PLAN.md preceded all vehicle runs. Width/storage rule and its numbers are ASSUMED. Four categories remain separate; physical crossing identity remains UNKNOWN. |
| 3: copied and extended helper | join_pair.py retains the copied graph helper and delegates joining to join_groups.py. Chains and disconnected groups share one changed converter run and one unchanged converter control. The original helper is unchanged. |
| 3: hard gates | Source fields, lane/street paths, existing turns, priority, far endpoints, interior road points, length displacement, warnings, isolated vehicles and outside text are checked. Failures refuse. Tiny real converter test exercises the accepted path; it is not a city result. |
| 3: many groups in a full map | publish.py merges gated local patches into an explicitly supplied source, checking exact text and fingerprints. Shared changed elements refuse instead of guessing a composition. This merger is tested with tiny fixtures; no new city map was built. |
| 3: actual sampled candidates | Three geometry candidates refuse: a new converter warning, lost priority, and an added lane path. The other nine are list-only or unclear. No accepted real-map join is supplied. |
| 4: trip translation | move_trips.py preserves identities, departures and number. The rejected control inspection translates all 1,151 local trips, zero lost, with 23 moved ends and distances. No accepted demand drawing follows from translation success. |
| 5: fixed sample and seeds | selection.json was written before vehicles: twelve groups, random seed 20270102, evaluation seeds 91001..91040. No replacement after a refusal. |
| 5: local extraction | one_way/cut_area.py retains whole edges intersecting 300 m radius squares. All contiguous source-route visits remain, including re-entry. Visit IDs keep the original ID in the ledger. External entry time is ASSUMED length/speed. |
| 5: forty paired comparisons | Forty baseline runs per sampled group are complete: 480 saved runs. Refused groups have no accepted after drawing: paired comparisons are NOT DONE. Final baseline totals are recorded in evaluation.json and checked by audit.json. |
| 5: delay, lock-ups, collisions | departDelay and timeLoss are separate, including lower bounds for unfinished cars; never-entered cars remain counted. Unfinished-run counts are lock-up screens, not proof of circular blocking. Per-run collision lane/position tables remain in compact records. |
| 6: named control | Exact twelve street ways and lane endpoints preserved; twelve isolated paths finish without warnings/collisions. The drawing still refuses the prewritten all-priority-path gate. Its residential path gains two yielding obligations (control_priority.json). |
| 7: protected slip lane | Inventory group g1517 is signalized and list-only. No turn ban, removal or rerouting is introduced. |
| Resources and restart | One native process at a time, one thread, fresh free -m gate, 1200 s native timeout. Evaluation saves each result and per-car archive before cleanup, checks fingerprints on resume, and yields after 900 s batches. Actual checkpoint continuation was exercised. |
| Tests without supplied city data | test_safety.py uses small fixtures. test_converter.py uses a tiny planar map and skips with a reason if SUMO is unavailable. No protected or large data is required by the tests. |
| Commit | .git is read only under AGENTS.md. No write or workaround is attempted; the runner owns the commit. |

The priority rule is deliberately stricter than checking only a main street:
PLAN.md requires every existing priority path to stay priority. The control's
rejection is a limitation of this implementation/rule, not an impossibility
proof for a different reviewed crossing construction. No gate was loosened
because of a demand outcome. The geometry-only candidate list is not a list
of physically certified or fully gated repairs.

The earlier short_links study supplies the distinction between lane length,
centre distance and storage, and the need for lane/priority/signal checks.
Its failure is not an impossibility proof either. Unlike those signalized
trials, signalized groups here remain unchanged. No source morning's lift
count is used to select this study's groups or seeds.


## Sceptical outsider findings

VERIFIED review: departPos=max was incorrectly interpreted as 5.1 m; fixed,
along with refusal of non-finite/out-of-range endpoints. Duplicate group IDs
could overwrite report entries; now rejected before files are created. The
original native suite tested pairs only. Added three-node refusal and graft
coverage; a native accepted three-crossing repair is still NOT DEMONSTRATED.
The first new chain fixtures failed because no outside width existed at the
middle node. Kept the rule and corrected the test to expect refusal.

TASK 2 remains an assumed screen, not proof of one crossing in reality.
TASK 3 has only local/synthetic accepted demonstrations, no certified full
candidate list. TASK 5 lacks all 480 after runs. TASK 6 meets the twelve-way
inspection requirement, but no fully gated control is delivered. These are
implementation/scope shortfalls, not errors proved in the brief. The earlier
report's broad hard-gate wording describes implemented checks, not proof that
all 578 groups passed them. Replaying original inputs cannot fill those gaps.

AGENTS resource, scope, withheld-data and fact-label requirements remain in
force. Root REPORT.md is the explicit reporting exception. Actual power-cut
recovery and real-street validation remain untested; the runner owns commit.
