# Sceptical self-review

VERIFIED review of TASK.md, AGENTS.md, ARCHITECTURE.md, code and retained outputs.
This is an internal review, not independent approval. All simulations are
SOFTWARE TESTS, not traffic in Ulaanbaatar. No simulation has passed an exam.

| TASK requirement | Evidence and judgement |
|---|---|
| Every reported name, including GONE | audit.csv retains 52 rows, source dates/references, coordinates or blanks, confidence, method and both-map signal status. Unresolved locations stay unresolved. |
| Find crossings from streets/landmarks | audit.py uses supplied streets, places and road nodes; searches.json retains alternatives. Search aliases are ASSUMED, not observed names. The review downgraded inferred landmark aliases. |
| Sure missing list and local questions | QUESTIONS.md and audit.csv; R16 is the sole sure missing candidate. Хайлааст stays likely. This is not a current street observation. |
| Unattributed main-road lights and origins | controllers.csv screens 80 controllers, unattributed.csv retains four. PROVENANCE explains builder mechanisms. Exact individual origins remain UNKNOWN; missing source tables were not reconstructed. |
| Text-only target variant | Freshly rerun six byte comparisons, existing map hashes unchanged. Whitelist: one junction type, 17 signal references, one controller. No changes to road/lane/speed/turn/request data. |
| Three programmes, neighbouring cycle | ASSUMED permissive/protected/equal, nominal 90 s from neighbours. Actual neighbouring actuated cycles UNKNOWN. |
| Chosen before any demand | NOT fully met: equal's realised-clock failure was found after 14 cut-outs. The correction and all retired evidence remain disclosed. No delay selected the correction. |
| Optional yielding west right | Three optional patches and isolated checks; physical identification ASSUMED. Optional demand sensitivity unrun. |
| Conflicts, yellow, clearing, all turns | pytest conflict/transition checks, six byte proofs and seven 17-movement isolated checks. Moving-car clearing estimate is not proof against blocked exits. |
| Shared controller, no trapped connector | geometry.json: one joined junction, external signal references only. Internal long stops still measured; an isolated pass does not certify congested safety. |
| PLAN before comparisons | PLAN has measures, expectation, diagnostic rules and correction history. Its chronological statement is a retained work record, not an independently timestamped preregistration. |
| Learned N then D cut-outs | All 80 complete, N before D. Ten N baselines reproduce the fault. Open boundaries, zero entry speed and omitted single-edge fragments are ASSUMED limitations; ledger retained. |
| Matched 30% city, all four families | NOT complete: 9/80 city runs, only two complete N groups, D_s42 baseline only, no D_s7 city. All city route bytes/seeds match source; 26,352/87,841 cars is below 30%. |
| Save, stop, resume, about three hours | Saved compact runs, hashes, lock, elapsed budget; controlled boundary-stop resumption recorded. Sudden physical power loss was NOT tested. File fsync plus rename lacks a directory fsync, so no power-loss durability guarantee is claimed. |
| All requested measures | measures.csv, comparisons.csv, per-run lane/car records: local/nearby lifts and long stops, city/cohort delay bounds, unfinished/lifted shares, internal waits, main service. Eventual upper delay unbounded for censored cars. |
| All-programme versus dependent outcomes | RESULTS reports only completed matched groups. Target events clear but protected/equal move queues upstream. Permissive has delay tradeoffs. No programme recommendation or city-wide conclusion. |
| README, tests, report, storage | Plain definitions in README; pytest plus isolated/clock/byte checks rerun in review. REPORT stays <=120 lines. Verification checks evidence <2 MB, all products <400 MB. |

| AGENTS requirement | Evidence and judgement |
|---|---|
| Read architecture and touched-folder READMEs | Read before work and reread during review, including evidence and retired evidence READMEs. |
| Owned folder only; maps read only | Git changes confined to reported_lights and required root REPORT. Source hashes checked. No original data modified. |
| No remotes, network or installs | No such action performed; installed SUMO/library fingerprints retained. This is a work record, not a system-wide activity audit. |
| Excluded counts/exams | No prohibited source read or searched for. Unknown stays unknown. |
| No demand/capacity tuning or jam repairs | City route bytes identical; only signal whitelist changes. Source teleport setting retained diagnostically. Cut-out exclusions explicitly prevent treating it as original city demand. |
| Never replace one fault with another | Failed nearby-jam/service/delay screens retained. No candidate accepted as a repair. |
| Labels and dated facts | REPORTED sources retain dates; MAPPED positions, ASSUMED choices, VERIFIED file checks distinguished. Source dates do not prove current street conditions. |
| Rule/expectation before comparisons | PLAN retained, with the equal-clock exception disclosed. Checks were not loosened. |
| SOFTWARE TEST, no exam | Explicit in report, README, RESULTS and evidence. No inference from the two city mornings; correlated learning days are not independent acceptance data. |
| One heavy process, one thread, <=30%, <=20 min | Serial executions, threads=1, recorded memory/time, route count checked. Review simulations use shorter 60 s deadlines. No other process killed. |
| free -m >=4000 before city | memory_check runs free -m before each simulation. Saved demand-run minimum was 4680 MB; review records remain separate. |
| Python/SUMO, simple comments, no private names | Uses installed libraries and SUMO 1.29.0. Paths are relative or resolved from the data root/home; generated work retains upstream headers. Tests run far below one minute per file. |
| <=400 MB, delete only own files | Verification totals; runner deletes only its own current outputs. Maps/cuts kept for stable restart fingerprints. |
| Stop survival | Finished result files persisted immediately; controlled restart tested. Physical power-loss behaviour remains uncertain as stated above. |
| Report <=120 lines, actual commands/results | REPORT corrected after review; historical output is distinguished from current checks. Requirement gaps remain explicit. |
| Local commit | AGENTS explicitly makes .git read only and assigns committing to the runner. No attempt to bypass it; runner must commit this review too. |

VERIFIED budget correction: the old counter omitted nine original isolated
checks (163.422 s). Their retained records now supply that charge; review
checks are charged too. The cumulative total stays below three hours.

VERIFIED repairs: inferred street aliases no longer automatically earn “sure”;
verification independently recomputes source baseline metrics and both event/trip
digests and checks saved seeds against source options. The main runner/common/
probe code and simulation inputs remain unchanged, preserving historical hashes.
Fresh clock checks can now bypass the cache with --force. Review check time is
charged to the same budget. safety_budget.py now automatically charges isolated
and clock checks, including failures; regression tests cover refusal and
interrupted-check accounting. Rerun an interrupted safety check before resuming
the demand runner. No extra city run or demand reduction was substituted.

Remaining gaps are failures or unknowns, not approvals: incomplete city matrix,
only two fully matched city mornings, unrun extra chance seeds, retrospective
equal correction, optional physical approach, actual timings, source origins,
and untested physical power loss. The brief's three-seed architecture standard
has not been demonstrated by a complete matched city experiment here.

VERIFIED final audit rerun: 52 reports, 7 sure, 21 likely, 24 not found;
one sure missing and four unattributed controllers. R02 (Гэсэр сүм) and R37
(Эх нялхас) were downgraded from sure to likely because their landmark aliases
do not independently establish the reported street corner. All 20 pytest
cases passed, including the new confidence and budget regression tests.
