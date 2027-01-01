# Sceptical review against the brief and project rules

VERIFIED sources: TASK.md, AGENTS.md, ARCHITECTURE.md, this folder's README,
all implementation/test files, retained artifacts and `review_results.json`.
All numerical outcomes below are SOFTWARE TESTS; no exam or real traffic
validation is claimed. This is a review, not final engineering approval.

## TASK.md, every point

| Requirement | Review finding and evidence |
|---|---|
| 1: try both methods, correctness then cost | VERIFIED historical runs and current tiny tests exercise pipe and C++ libsumo. Both preserve current-morning outputs. Native API is selected because pipe precision changes learner edge inputs. Historical timings are single shared-host observations, not a universal rank. |
| 1: do not trust waiting time | VERIFIED tiny full trace and waiting proof show intentional-stop and threshold/clock counterexamples. Road-end resets in general remain UNKNOWN; no such general claim is made. |
| 2: unchanged tiny/cut-out/city traffic | VERIFIED review rechecks retained trip attributes, routes, exit times and individual lift events across methods, and city against its source. The native API's entire ordinary XML data also matches source. These are historical simulations, not new city runs under revised persistence code. |
| 3: every stand, roads, end reason, unique cars | VERIFIED current live tiny tests match full-reader intervals and unique IDs; historical cases retain interval records. Arrival is explicitly mapped to drove on; unexpected removal has its own honest reason. Entry waiting is separately saved at tripinfo precision. |
| 4: full-recording comparison | VERIFIED review repeats compare/measures.stands and the full-interval reader: 55 intervals, 32 unique cars; creep across cuts, repeated stands, lifts, recovery and cutoff. |
| 5: 15 D_s42 cases, resumable, spread/delay | VERIFIED 15 historical manifests and retained-file/source hashes; all aggregate delays recomputed from source. 22 car occurrences and summary statistics reproduce. Deleted replay trip/route files prevent an independent repeat of most per-car preservation checks. Original flags are historical evidence only. |
| Function, README, tests, report | VERIFIED eight API inputs match sumo_command; fixed routes and whole-second boundaries only. All pytest files rerun; fresh tiny simulations exercise revised code. REPORT.md remains at most 100 lines. |

## AGENTS.md, every rule group

- VERIFIED scope: only this folder and required top-level REPORT.md changed.
  Architecture and folder README read; no benchmark or supplied data edited.
- VERIFIED data scope: only supplied map/learned files used. No missing count,
  exam or private observations searched for, rebuilt or requested.
- VERIFIED no repair by demand/capacity: no city trip removed, no driver or
  map setting changed for movement, and source teleport settings retained.
  Toy geometry/types and cut-out timing remain ASSUMED fixtures.
- VERIFIED fact labels: outputs are software facts; geometry is MAPPED
  (OpenStreetMap), model/test choices ASSUMED. Street survey dates and real
  traffic validity remain UNKNOWN. No source field becomes street truth.
- VERIFIED declarations: PLAN.md precedes original comparisons and the review
  tests; failures/nulls remain recorded. No statistical stand limit proposed.
- VERIFIED resource evidence: retained memory checks exceed 4000 MB; recorded
  simulations below 20 minutes, one SUMO thread and supplied REPORTED 30%
  demand. Review tests are sequential tiny simulations, not full-city reruns.
- VERIFIED resource exception in this review: a second historical audit read
  was accidentally started before the first finished. It was cancelled as an
  owned process (exit 130); the final audit then ran alone. No simulations
  overlapped. This was a breach of the one-heavy-process rule, not a pass.
- VERIFIED environment: existing Python/SUMO/compiler only; no network,
  installations, remotes or pushes. No process not started here was killed.
- VERIFIED maintainability: standard-library code, plain README, short comments;
  five pytest files, each well under a minute in the completed suite.
- VERIFIED privacy: generated test temporaries removed; retained headers and
  text checked for private paths. No author/model names added to files.
- VERIFIED storage: retained files remain below 400 MB; only generated test
  temporaries removed. Ordinary learner evidence remains for independent review.
- VERIFIED crash-safety repair: old code synced JSON but not referenced output
  files or directory entries. New save syncs sibling files before publication,
  then the record and directory chain within the owned folder. Failure injection
  checks no marker is published after failed output sync. UNKNOWN: actual
  hardware power-cut behaviour; no physical interruption was performed.
- VERIFIED stricter validation: malformed lift warnings and duplicate XML IDs
  now fail; low-level unmeasured baseline totals are null; unsupported fractional
  boundaries fail before a process starts. No numerical counting rule changed.
- VERIFIED provenance: old simulation/code fingerprints were NOT rewritten.
  Revised-code replay refuses stale caches. Use review_evidence.py to inspect
  history; fresh output folders for new runs. Old timestamps/costs are historical.
- VERIFIED commit exception: .git is read-only by explicit supplied instruction;
  the runner must commit. No workaround or attempt to write .git was made.

VERIFIED report corrections: distinguish historical simulations from current
checks; qualify deleted spread raw evidence; remove any implication of tested
hardware power-loss recovery; document the fixes and resource exception.
