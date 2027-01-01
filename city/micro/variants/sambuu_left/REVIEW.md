# Sceptical review against the full brief

VERIFIED (review commands in REPORT.md): all 26 code tests reran; this includes
207 single-car trials. All five map restorations reran. The 12 historical city
experiments were NOT repeated. Their raw outputs were deleted, so their stored
summaries cannot be independently remeasured here. Record consistency is weaker
than a fresh city replay. All results remain SOFTWARE TESTS; no exam has passed.

VERIFIED defects repaired: the documented pytest command failed after cleanup
(4 passed, 14 setup errors). conftest.py now creates the permitted temporary
parent. Reports no longer call sparse observed booleans general conclusions.
They label the cut-out gate insufficiently established, keeping its failed
threshold unchanged. The patch audit now independently restricts changed keys
and checks retained junction attributes and conflict-table bits. Capacity claims
now distinguish fixed road geometry from changed signal service. Continuation
workers flush checkpoints to disk; a flush-failure regression preserves old data.
Historical simulation code and records were not rewritten to pass the review.

VERIFIED implementation/evidence coverage; PARTIAL means the original work did
not fully establish the requested point. ASSUMED choices remain assumptions.

| TASK.md point | Review result and evidence |
|---|---|
| Named place, nodes, controller and west turn | VERIFIED constants and source.local.xml; place.svg and neighbour index. West is Хувьсгалын зам, east is Ж.Самбуугийн гудамж. |
| Required reading | VERIFIED architecture, decisions point 5, jams3 summary/light_traps.py, short_links results, variants README and shared check descriptions read. |
| Real rule/light UNKNOWN; map hint; dated reports | UNKNOWN real control retained. MAPPED relation IDs are supplied by TASK.md, not independently fetched. REPORTED 2022 timing and January 2025 plan remain unverified street reports. |
| Three rules, fixed cars/times/ends | VERIFIED historical input assertions, accounting summaries and route-audit flags. Independent comparison of deleted full route files is unavailable. |
| Turn scope | VERIFIED fresh scan of supplied routes: final-pair users and specified south-west three-edge users are identical: D42/16 17, N42/16 38, D7/18 21. The implementation removes the final connection for all entries. |
| Reroute only affected cars using learner | PARTIAL: same Router.best algorithm/tastes/U-turn penalty; empty-road costs replace unavailable learning memory. Exact historic policy state is not reproduced. |
| At least two protected splits | VERIFIED 8/12-second ASSUMED arrows, green taken from phase zero. |
| Same cycle and usual clearance | PARTIAL: nominal 90 s and 4 s yellow preserved; actual actuated cycles differ. Physical clearance adequacy is UNKNOWN. |
| Ban with/without freed green | Degenerate: source has zero exclusive green. Labels alias identical input, not independent reuse experiments. |
| Conflicts and other paths | VERIFIED original signal checker; 207 isolated route/start-lane trials pass. They allow lane changes and do not prove each precise lane chain under queues. |
| Other map bytes unchanged | VERIFIED restored checksums and reread outside-byte hashes. New independent footprint tests reject unrelated edits. |
| PLAN before demand | Historical PLAN preserved with later resource and functional-test addenda identified; no retrospective claim that all addenda preceded original runs. |
| Learned cut-out first | VERIFIED six PERMISSIVE cut-outs. No learned-demand variant cut-out comparisons. One positive control is insufficient for a general reproduction claim. |
| Whole city D/N at 30% | VERIFIED 12 records, 26,352 scheduled per run, two D blocks and one N block. N_s7 has no city block. |
| Matched mornings/seeds; repetitions | VERIFIED cases match within block. PARTIAL repetition: neither track reaches the declared minimum three; twenty independent mornings unavailable. |
| About three hours | Recorded demand time 8871.256 s; admission proxy leaves 1929 s versus 4099 s estimate. Preparation/build time is omitted, so this is not a measured full-workflow remainder. |
| Sequential, saved, resumable | VERIFIED one-case execution and cached-input rejection tests; old code used atomic rename. New continuation writer adds file/directory flushes; no physical power-cut test. |
| City/junction delay bounds | VERIFIED stored definitions: scheduled elapsed minus fixed ASSUMED original road-speed reference. Junction measure is whole-trip delay of a fixed original cohort. Upper bounds are conservative/unbounded. |
| Lifts and unfinished | VERIFIED event counts and unfinished totals retained. Unique lifted-car shares were not saved; an event rate is not a car share. |
| 300-second stops | VERIFIED stored distinct IDs from continuous speed <0.1 m/s, including recovered cars. Different from shared stuck check's 2 m progress rule; that check is unchanged. |
| Left-turners' time | VERIFIED whole-trip elapsed lower bounds for fixed original turners, not time only inside the turn. |
| Detours and neighbours | VERIFIED assigned length changes and neighbouring visits. PARTIAL: observed throughput was not retained. |
| Conditional table/no ranking | Corrected small-sample rows to CANNOT TELL. Construction facts are separate; no recommendation or congestion ordering. |
| Street observations | Table specifies signs/markings, simultaneous lamps, busy-cycle timings and waiting/stop-line positions. Software history and model validation cannot be settled by one street observation. |
| Plain README, report <=120 lines, evidence <2 MB | VERIFIED final size/line checks in REPORT.md. |

| AGENTS.md rule | Review result |
|---|---|
| Scope/read-only data/no remotes | VERIFIED changes confined to owned folder and required root REPORT; no remote or data writes. |
| Omitted counts/exam data | Not searched, reconstructed or requested. No field validation is claimed. |
| No trip cuts, capacity inflation, fault swapping | Input count retained; no added lanes or speed increases. Effective service changes with the tested rule. No case accepted as a repair. |
| No teleport/impatience/jam repair | Historical source 300 s lift/collision settings retained diagnostically; all failures shown. Not a no-teleport acceptance study. |
| No weakened/skipped checks | Original shared checks run per record; FAIL/INCONCLUSIVE retained. Three-seed no-teleport service gate and whole-city geometry remain unsatisfied. |
| Four fact labels/unknowns/dates | Street facts classified MAPPED/REPORTED; alternatives ASSUMED; software evidence VERIFIED. Real controls and old-report outcomes UNKNOWN. |
| Declare pass rule/expectation; failures | PLAN retained; review regression expectations precede reruns. Initial clean-checkout errors recorded; no thresholds relaxed. |
| Every result SOFTWARE TEST/no exam | Retained throughout. Code tests do not certify city traffic. |
| One heavy process/thread, <=30%, <=20 min | Historical command manifests checked; 1190 s SUMO timeout, max recorded case 1116.783 s, 26,352 inputs. Review tests/restorations run sequentially. |
| 4000 MB guard/no foreign process kills | Historical refusal at 3930 MB retained; all launched run manifests >=4000 MB. No foreign process killed. |
| No network/installs; provided environment | VERIFIED local commands only; no installation. |
| Simple code/plain comments/words; no private paths | README explains terminology. No private absolute paths retained; required street names retained. |
| pytest files about a minute | VERIFIED complete 26-test suite 5.54 s in this review. |
| Files <400 MB; delete only own files | Restorations keep at most one temporary city pair; generated .work removed after checks. Evidence stays below 2 MB. |
| Resume sudden stop | New pre-rename flush-failure test passes. Physical crash recovery and dependency-version changes remain untested. |
| REPORT exact outputs, limits, wrong brief assumptions | Corrected report distinguishes nominal cycle, zero freed green, unavailable history and actual omissions. |
| Local commit | BLOCKED by final explicit rule and workspace permissions: .git is read only; runner commits. No bypass attempted. |
