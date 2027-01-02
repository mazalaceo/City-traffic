# Independent self-review against all briefs

All observations below are SOFTWARE TEST findings. No traffic exam has passed.
VERIFIED refers to local code/output checks; REPORTED refers to the briefs.
The latest scope cancels superseded runs; this audit does not restart them.

Before the byte-comparison rebuild: require the same full one-way and full-wide
hashes as the saved proofs, and exact preservation of every unrelated block.
Expect identical hashes; corrected proposal lane lengths must come from the
converter, excluding junction space. No proposal vehicle run is permitted.

## TASK.md

| Point | Assessment and evidence |
|---|---|
| 1 city rule inventory | Partial knowledge, not complete obedience proof. inventory.py now includes horse/trolleybus and signed size tags. 370 rows, 15 conditional tags, 7 active ignored cases; 332 obedience rows UNKNOWN. No other rule repaired. |
| 2 surgical direction patch | Historical patch_checks.json, directions.csv and reachability.csv support 28 removals, byte preservation, 124 components, zero new nearby reachability losses and legal/refused single-car paths. `osm` is explicitly unsupported by deletion-only patch; widening supplied separately. Western four-lane claim remains unresolved. |
| 3 trip ends | moved_ends.csv and trip_checks.json support 87841 ids/times, 172 moved ends. Stub handled later. Displacement metres are not extra driving distance. |
| 4 area/demand/learning | Tools preserve complete planned visits and label entry rules. Boundary is a whole-edge envelope, not exact clipping. Learned sources cannot be multiplied above their supplied share. Re-entry dependency and outside feedback are absent. Source projection is lane-0 based, ASSUMED. South runs supersede large all-demand comparisons. |
| 5 new-street input | variant.py and map_tools.py provide local geometry/turn gates. Historical invented example passed. Signals/roundabouts and arbitrary unsplit attachments refuse. No real proposal congestion comparison. |
| 6 comparison grid | Original grid superseded by TASK2/TASK3. Completed large 30% and large null results retained; cancelled cases are not silently counted as completed. |

## TASK2.md

| Point | Assessment and evidence |
|---|---|
| 1 widen review/full map | check_wide.py checks movement sets, 170 priority pairs and lights; historical 121 isolated movements and full-map proofs retained. Side links grow 15.35/15.24 m; bridge lane use ASSUMED; west stays two lanes. widen_ring.py untouched. |
| 2 no learning FCD/speed | speed_proof.json supports equal accounting on 16846 same-seed cars. TASK3 diagnosis subsequently required learning traces. |
| 3 run sequence | before-100 ten days completed. Remaining large runs/frozen wait explicitly cancelled in TASK3. Supplied wide training was not repeated. |
| 4 split | Existing four concrete directions have zero stored free-time error; isolated link records retained. Audit fixes reject invalid/symbolic positions, route references and existing piece ids; duplicate bend vertices removed. Geometry and lane-0 remapping limitations remain explicit. |
| 5 real proposal | Picture, split ledger and historical 8 cut-out/2 full-map single cars retained. Historical maps used forced usable 78 m; corrected builder uses converter lengths. Static corrected copies are separate and NOT vehicle-tested because TASK3 forbids runs. No congestion comparison occurred. |
| 6 reports/demand distinction | Building-end 100% and main-road 30% clearly separated; no demand-scaling inference. |

## TASK3.md

| Point | Assessment and evidence |
|---|---|
| 1 south repeated runs | All 20 learning/40 evaluation records exist. Reanalysis checks ids, input departures, partitions, stands/recovery, both delay means, queues, collisions, seeds, frozen routes, runtime options and recorded memory. Counts unchanged: drained before 6/20, wide 20/20; 95% gate 14/20 and 20/20. |
| 2 lock-ups | 16 candidate-component runs; detailed 7201 example and snapshot figure. Dependencies are ASSUMED, not direct SUMO blocking queries. Cause remains UNKNOWN; proposed tests cover drawing/short pieces, priority, clearance rule and direction. No repair. Recovered 578-car stand in wide 7210 is retained. |
| 3 collisions | 205 events with per-seed/place ledger; 92 unchanged collider shapes; two inherited overlap candidates, not proof of faulty drawing or causal victim lane. This part remains causally unresolved, not reported as solved. |
| 4 cancelled runs | No further large-area 100%, 30% or proposal run in this audit. |
| 5 final tools/cleanup | Useful graft/car-check functions moved to map_tools.py; one-off scripts removed. README lists final tools. Core executed sources remain archived in ignored work for provenance. |

## AGENTS.md and regression findings

- VERIFIED read-only sources and scoped writes; no remotes, network, installs or sealed data access.
- VERIFIED simulator commands/memory records show one thread, no lifting, complete accounting; no city-wide demand simulation. Source-statement findings are labelled REPORTED/ASSUMED.
- Historical actual power failure was not tested. Controlled checkpoint/log interruption was tested. Audit makes preparation atomic and rejects tampered inputs; new regression tests cover interrupted copying and preparation.
- Grafts now reject missing edits, duplicate/colliding keys and coordinate-system/type changes. Single-car caches now require map, movement and output checksums; unsigned historical outputs cannot be silently reused.
- The first static audit retry refused an existing partial output. The next rebuild exposed distinct id-less roundabouts sharing a key; keys now preserve their full text. A regression covers both roundabouts. Missing new block types also refuse instead of silently dropping additions.
- Completed reanalysis formerly trusted too many aggregate fields; it now independently recomputes them from per-car/queue/collision records and verifies frozen routes.
- All pytest files rerun, including added tamper/failure tests. Final command and output are recorded in REPORT.md.
- Kept evidence must stay below 2 MB, report below 120 lines, our generated files below 400 MB. Only our generated files may be removed.
- Commit remains runner-owned: .git is explicitly read only; no bypass or remote action is attempted.
