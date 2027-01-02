# Sceptical review against the brief and rules

SOFTWARE TEST only. VERIFIED evidence is named below. ASSUMED screens are not
street facts. This review does not certify a city map or a complete mechanism.

## TASK.md, in order

| Point | Review finding and evidence |
|---|---|
| 1. Plan before cars | REPORTED chronology in the work log; PLAN.md retains the original choices and later corrections. A standalone timestamped version for every pilot is not retained. Safety rules were not loosened. |
| 2. Inventory and a/b/c | VERIFIED inventory rerun and source permission checks. PARTIAL: b/c are non-t geometric proxies, not established physical street identity or proof of room. The rough counts remain unreproduced. Radii are calculations from rounded polylines, not an engine-provided steering radius. |
| 2. Car-circle sensitivity | VERIFIED diameter_sensitivity.csv calculations under ASSUMED car geometry. Wheelbase, tyre path and kerbs UNKNOWN; no real-street impossibility is established. |
| 3. Fixed random sample | VERIFIED test_review.py reproduces the exact seeded draw from the used lane rows. The named case is appended; none substituted. |
| 3. Through traffic and gaps | PARTIAL: 20 cases have independent incoming streams, case 17 has following traffic only. Gaps are ASSUMED scheduled departure gaps; exact headways at the conflict point were not measured. |
| 3. Body, collisions, clearance, controls | VERIFIED saved FCD-derived rectangle measurements and detector XML summaries; complete 20-seed grid, control completion and zero collisions. Three case-12 clearances per unchanged variant stay UNKNOWN; the separate fine-step grid measures all 60. Rectangles are ASSUMED rigid bodies and not a full steering model. |
| 4. Mechanism and tiny pytest | VERIFIED mutual foe/yield bits and rerun two-movement counterexamples. PARTIAL: unsafe waiting and boundary-sensitive timing are demonstrated; the exact engine algorithm, minimality of the construction and the reason for every detector disagreement are not proved. |
| 5. Waiting repairs | VERIFIED five actual changed variants, with all unrelated paths/rules checked. Most other variant files are unchanged and NOT APPLICABLE. Both named alternatives fail; case 5 is a null comparison. No delay/flow ranking. |
| 5. Endpoint move | INCOMPLETE: inspection of two reference lines does not exhaust map evidence. No supported endpoint was established; no speculative move or turn deletion was made. |
| 5. No exchanged fault | VERIFIED structural gates; other_path_waiting_checks.csv adds a post-run static audit. Case 4 already failed the original overlap gate; the extra 0.001622 m2 intrusion flag does not alter that verdict. Its small area is sensitive to rounded geometry and is not a demonstrated street conflict. |
| 6. Every other main-street site | PARTIAL: sorted registers cover exact main classes, direction-s streams, split waiting paths and tight candidates. They do not exhaust moving-body conflicts, bent through routes, link classes, or other car dimensions. Collision occurrence remains UNKNOWN outside tested cases. |
| 7. Beginner guide/tests/report | VERIFIED README.md, REPORT.md, the complete rerun and new aggregate/sample/provenance tests. Results and remaining gaps are stated explicitly. |

## Every AGENTS.md rule, including its appended limits

| Rule | Finding |
|---|---|
| Architecture, README, whole brief | VERIFIED documents read; this review read all study source/test files and the report. |
| Write scope; remotes/push | VERIFIED current git diff stays under tight_turns/ and REPORT.md. REPORTED execution history: no remote use or push. |
| Read-only maps/data; v25x only if named | VERIFIED v25p source SHA-256 unchanged; no v25x input. Other named datasets are not needed by this brief. |
| Omitted count/exam data | REPORTED tool history: not accessed, rebuilt or requested. Model route occurrences are not measured traffic counts. |
| No trip cuts/capacity fitting | VERIFIED routes are identical across paired variants; speeds, widths, lane counts and unrelated priorities remain unchanged. ASSUMED common 150 m laboratory boundary extensions add storage at entrances; they are not a city capacity repair. |
| No teleport/impatience/jam repairs | VERIFIED commands disable teleports and warn on collisions without removing cars. No impatience or jam repair option is set. |
| Fact labels/unknowns | Corrected overclaims about physical classification, completeness, heading, endpoint support and engine mechanism. Geometry MAPPED; body and circle approximations ASSUMED. |
| Pass rule/expectation before comparison | PLAN.md records original rules and corrections; no gate loosened. The added other-path audit is post-run, not represented as a preregistered numerical gate. |
| SOFTWARE TEST; no exam | VERIFIED all conclusions here remain software observations, not city traffic or accident forecasts. |
| One heavy process/thread; no city run; 20-minute cap | VERIFIED recorded commands/timeouts and input sizes. REPORTED execution history: sequential execution, no city run, no unrelated process killed. Review reruns were sequential. |
| Python/SUMO/local libraries; no installs/network | VERIFIED local executables and offline schemas; REPORTED history: no installs or network requests. |
| Simple comments/beginner explanations/private names | VERIFIED source/docs inspected; technical terms explained. Paths refer to the supplied project/data/library locations. |
| Pytest files about a minute | VERIFIED whole review suite finishes in seconds; slowest calls recorded in review_pytest_output.txt. |
| Report/commands/output/local commit | VERIFIED revised REPORT.md and fresh output files. Commit remains the runner's job: the later explicit read-only .git rule forbids attempting it or bypassing it. |
| Learned morning definitions/chance | Learned datasets unused; the brief specifies v25p route uses. VERIFIED all twenty planned seeds retained; single-seed tiny fixtures are counterexamples, not estimates of frequency. |
| Own storage and deletion | VERIFIED size below the stricter 100 MB task limit; only own pytest temporary files removed. Earlier pilot records retained and excluded from final totals. |
| Memory at least 4000 MB; wait if low | VERIFIED memory() checks before every simulator. The review started with 13,068 MB available; no low-memory bypass. |
| Survive stop/save each run | VERIFIED file fsync + atomic rename and resume matching; real power-loss recovery was not exercised. A last missing filename would be rerun. Tiny proof evidence now saves exact commands and hashes after each run too. |
| Separate entrance and road delay | VERIFIED per-run totals and per-variant means. REPAIRED missing per-gap means in gap_results.csv; tests independently recompute all 189 gap rows. |

The primary execution files and maps were not changed during this review.
Their saved input fingerprints therefore stay valid. The 7,560-run experiment
was audited, not rerun; pytest reran all tiny simulation proofs. Remaining
partial requirements above are genuine gaps, not waived checks or approvals.
