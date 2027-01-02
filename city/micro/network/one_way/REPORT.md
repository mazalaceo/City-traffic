# Independent review — SOFTWARE TEST only, review required

VERIFIED means local named code/output evidence; MAPPED means OpenStreetMap;
REPORTED means a supplied finding; ASSUMED means a modelling choice.
No simulation has passed a traffic exam. Causes marked UNKNOWN remain unknown.
Every point of AGENTS.md, TASK.md, TASK2.md and TASK3.md is assessed in
`city/micro/network/one_way/AUDIT.md`; final tools are listed in its README.md.

VERIFIED review repairs:
- `map_tools.py`: reject missing/colliding graft keys, metadata changes and silently
  dropped block types; distinguish id-less roundabouts. Require map/movement/output
  fingerprints before reusing single-car results. Historical unsigned caches refuse.
- `south_area.py`: stage copies and end projection; reject changed prepared trips.
  Interrupted preparation cannot publish partially projected demand as complete.
- `split_road.py`: remove duplicate bend vertices; reject existing piece ids,
  invalid/symbolic positions and separately referenced routes; remap inline routes.
- `inventory.py`: include horse/trolleybus and signed size limits; stop treating one
  representative class as proof of access for an entire vehicle category.
- `south_report.py`: independently recompute car partitions, stops/recovery, both
  delay means and the 95% gate; check queues, collisions, lifts, memory/options,
  seeds, frozen routes, input hashes and paired schedules. Add the documented --out.
Regression tests cover stale caches, missing graft edits, distinct roundabouts,
interrupted preparation/copying, invalid split inputs and a false standstill total.
`widen_ring.py` was not changed. Saved south maps, trips and settings were unchanged.

VERIFIED static rebuild (`evidence/audit_maps.json`): original full one-way hash
08cdfe58d4ff502036b941d20e708be228eb3fd797d26a04666defb137a5c550;
original full-wide hash
0733897497c702b7666435747c64a5ca71aff17ef3bf83f5f58caefe3f69e3a9.
Both reproduced; unrelated text preserved. The first retry refused an existing
partial output; the next exposed the roundabout key defect, now regression-tested.
Separate corrected proposal copies are in work/one_way/audit, STATIC ONLY.
Historical proposal maps forced usable lanes to 78 m, counting junction space twice.
Corrected usable lengths are 57.44/59.86 m; historical single-car results do NOT
validate these copies. TASK3 forbids further proposal runs; none were made.

VERIFIED retained earlier evidence: 28 reverse ring edges removed; 124 strongly connected
components before/after; zero new nearby reachability losses, with 219 inherited
unreachable pairs listed. Legal ring car arrived at 148 s; reverse was refused.
87841 trip ids/departures preserved, 172 moved ends. Metres mean displacement,
not extra driving distance. Sources: patch_checks.json, trip_checks.json and ledgers.
Wide structural review: 170 distinct-approach priority pairs; only three stub
movements lost; six inherited asymmetries retained. Historical 121 isolated wide
movements passed. Side links grew 15.35/15.24 m; bridge lane rules are ASSUMED.
The west remains two lanes despite the MAPPED four-lane claim: unresolved.
Inventory now has 370 rows, 15 conditional tags, seven active ignored cases and
332 obedience answers UNKNOWN. This is not complete proof of city-wide obedience.

VERIFIED south reanalysis (`evidence/south_runs.csv`, south_summary.json):
20 learning and 40 evaluation mornings, 3738 visits from 3405 source cars each.
Ten learning days per map, then paired seeds 7201–7220; ids/departures preserved.
Projection moved 258 retained-road ends using lane 0 as ASSUMED reference.
Learning drained before 4/10, wide 10/10; wide day 7 lock was not reproduced.
Evaluation drained before 6/20, wide 20/20. ASSUMED 95% gate: 14/20 and 20/20.
Before: finished 1848–3738, waiting 0–712, active/standing300 0–1178;
mean waiting to enter (departDelay) 0.46–689.46 s; road delay (timeLoss)
56.27–1394.36 s; observed bridge-edge users N 136–1013, S 261–936.
Wide: finished 3738, waiting/active zero, standing300 0–578;
mean entry wait 0.43–159.48 s; road delay 53.29–333.83 s; bridge N 1013, S 936.
Wide 7210 recovered all 578 five-minute stops but had 78 collisions: not clean.
The chief's REPORTED before 0/5 differs from our 6/20; seeds/projection differ,
so no causal attribution to projection alone is justified. Ten days do not prove
route convergence. Bridge use is not guaranteed full crossing for unfinished cars.

VERIFIED 16 runs have candidate waiting components. Before 7201 at t=6442:
nine-car candidate around 480748150/dead-end 10000000217026, stem 9.60/9.59 m;
v19295 front at 1.25 m, v65103 at 8.76 m; opponents v5517/v558, major-road
cars v13136/v55291. Stop onsets about 3579–3630 s, with one-second uncertainty.
Five-metre bodies and dependency links are ASSUMED, not direct blocker queries.
Cause remains UNKNOWN. Proposed tests, none run and no repair:
- Drawing/short stem: replay body/junction clearance, preserving movements/lengths.
- Priority: query actual blocking cars, signal state and request rows in one replay.
- Crossing-clearance rule: test entry without whole-vehicle exit space, same demand.
- Direction: geometry-controlled ablation at equal total width/trips/learning.

VERIFIED 205 evaluation collisions: 72 before, 133 wide. Per-seed/place ledger:
`evidence/south_collisions.csv.gz`; place totals: south_collision_places.json.
92 collider shapes already exist in before. Two before events, 7205/7215, have
inherited parallel-overlap candidates at cluster_10000000057678_10000000057682:
paths 5/6 share 15.18 m. Shared entry can be legitimate. A drawing CAUSE and the
actual victim lane remain UNKNOWN; this brief point is not causally resolved.

VERIFIED large-area null: ten before learning mornings finished 5291–8207/16846.
Mean entry waits 1460.81–2225.84 s and road loss 1351.09–1621.16 s remain separate
in large_area_null.json. REPORTED wide range: 5681–7253. REPORTED first full roads
0.7–1.2 km north have ASSUMED lights; no ring inference is possible. TASK3 cancels
further large 100%, frozen-route waiting and unfinished 30% cases; not restarted.
Building-end 100% demand is experimental; main-road 30% is different, not comparable.

Exact successful review commands (from repository root):
```
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python3 city/micro/network/one_way/map_tools.py --audit-dir work/one_way/audit
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python3 city/micro/network/one_way/inventory.py
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python3 -m pytest -q -p no:cacheprovider city/micro/network/one_way --durations=10
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python3 city/micro/network/one_way/south_area.py
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/one_way/south_geometry.py
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/one_way/south_plot.py
```
Real outputs: `33 passed in 1.58s` (slowest test 1.10 s); inventory 370/15/7/332;
`Verified identical full one-way/wide hashes; separate corrected proposal maps built without simulation`;
`SOUTH COMPLETE` with the unchanged ranges above and `candidate cycle runs 16`;
`Collision review: 205 events; 2 inherited overlap candidates`. Plot exits zero.
Every pytest test reran; cancelled historical simulations were not repeated.

Limits: free north exit/fixed south arrivals, whole-edge boundary and lane-0
projection are ASSUMED; outside queues and re-entry dependencies are absent.
Actual power failure was not tested; controlled interruption was (restart.json).
Executed sources remain archived under work/one_way/south/source_used; final tools
integrate snapshot capture and stop-onset correction. Unneeded one-off scripts removed.
Source data remain read only; no remotes/network/installs/sealed inputs accessed.
VERIFIED evidence: 338822 bytes; generated work: 291068067 bytes, both below limits.
.git is explicitly read only in AGENTS.md; the runner must make the local commit.
