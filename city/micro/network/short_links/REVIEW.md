# Sceptical review against the brief and work rules

VERIFIED statements below refer to source code, retained evidence, or the
review rerun described in REPORT.md. ASSUMED choices remain assumptions.
This is a SOFTWARE TEST review. No simulation has passed an exam.

## TASK.md, point by point

| Requirement | Review finding |
|---|---|
| 1: all directed roads under 5 m, main-road contact | VERIFIED inventory code uses minimum lane length, differing endpoints, secondary-or-higher including link classes. The link-class inclusion is ASSUMED and disclosed. |
| 1: length, centres, lights, lanes | VERIFIED CSV gives every lane length, model junction controls and width/count. These are model attributes, not street observations. |
| 1: learned N morning cars | VERIFIED ten source route files are read; each car counts once per directed edge. Repeat visits are not additional cars. |
| 1: thirty untouched N mornings and share | PARTIAL: all logs and collision lifts counted, with deduplicated union. Exact event positions are absent. The 50 m result is a conditional lane-centreline bound, not the requested exact count. |
| 2: plausible ROOM from all crossing-street needs | PARTIAL: the tested rectangles use the widest crossing approach for each connector, not a proof of a minimum envelope containing all approaches. The straight-screen and node centring are extra ASSUMED conventions. Failing these rectangles does not establish that every permissible ROOM is impossible. |
| 2: ROOM shorter than 7.5 m | VERIFIED the tested construction fails storage. Keep this narrower conclusion; a road that is genuinely short is not extended by decree. |
| 2: JOINED with old turns, lanes, priority | NOT FULFILLED: a plain local join loses lane paths and adds one at Zaluu. Complete composed priorities were not built/proved. Rejection is correct, but is not delivery of the requested JOINED drawing. |
| 2: same light programme state for state | NOT FULFILLED for JOINED: old gate sequences conflict with a single entry decision and converter control IDs change. No general impossibility theorem follows. ROOM semantic local programmes agree. |
| 2: no additional lanes/turns/green/speed | No alternative is accepted. Normal lane fields are checked, but JOINED adds a turn and internal-speed preservation is not established. A rejected trial must never be used as a repair. |
| 3: patched city maps | PARTIAL: rejected maps were generated and load-tested; small patches recreate them. No compliant city map is delivered. Large temporary copies are removed. |
| 3: outside places byte identity | VERIFIED outside explicitly selected XML elements. This masks complete incident-road elements; far endpoints and non-geometric lane fields are checked separately. It does not prove geometric locality of every point or minimum junction size. |
| 3: light conflicts | VERIFIED existing signal checker is invoked on local drawings. This does not establish a valid complete city JOINED controller mapping. |
| 3: all old paths | FAILED: missing lane paths are retained as failures. Edge adjacency alone is weaker than lane feasibility. |
| 3: overlaps not worse | NOT DONE: no repaired-map comparison was run because no alternative passed earlier gates. All thirty TODAY overlap checks fail. |
| 3: load without new warnings | ROOM passes this load check. JOINED fails due to unknown controller IDs in city copies. |
| 3: every learned route, changed cars | VERIFIED fifteen morning files against four alternatives. JOINED Zaluu cannot translate 82 route instances; this requirement fails for that drawing. |
| 4: prewritten tests and expectation | Original PLAN remains unchanged. REVIEW_PLAN records new review expectations before reruns. The prior pooled-lane screen was strengthened after the initial runs; it must not be described as the original exact predeclared rule. |
| 4: one car per path, three seeds | VERIFIED 126 TODAY trials. No repaired trials; all alternatives fail preceding gates. Thus the requested complete drawing comparison remains unfinished. |
| 4: five mornings x three seeds, all three drawings | Thirty TODAY cases are rerun. ROOM/JOINED demand cases are not run. This is a stopped study, not a completed three-drawing experiment. |
| 4: TODAY reproduces city jam | Same-case lane matches are only a necessary screen. Arrival timing and removal settings differ; identical blocking chains are unproved. Boundary-held queues are not independently excluded by lane matching. |
| 4: lifts, standing, bounded delay, unfinished | VERIFIED retained metrics. Fixed loss of later local stops, gap handling and duplicate trip detection. Added insertion-delay counts. Delay bounds are relative to an ASSUMED full-edge reference, not street delay or SUMO timeLoss. |
| 4: no better-map verdict | Observed: no such verdict and no city performance run. |
| Physical interpretation/photo or visit | README/RESULTS state UNKNOWN kerbs, widths, stop lines, legal turns and signal observations; neither trial validates the street. |
| REPORT <=120 lines; evidence <2 MB | Checked again at finish. Rejected maps and raw FCD remain temporary. |
| Local commit | TASK says runner commits; staging is attempted, not bypassed if the configured read-only Git directory blocks it. |

## AGENTS.md, point by point

| Work rule | Review finding |
|---|---|
| Read architecture, brief, folder README | Read/reviewed; owned folder and evidence README describe the actual workflow. Prior source crossing and jam documents inform the scope. |
| Only owned folder; no remotes/push | Git status is checked. Only the new study folder and explicitly required root REPORT are edited. No remote command or network is used. |
| Supplied data read-only | Inputs are streamed, never rewritten. Old input fingerprints are compared with the rerun. |
| Omitted count/exam data | Not searched, reconstructed or requested. |
| Do not cut trips/raise capacity/fit assumptions to flow | Cut-outs are explicitly authorized; all local visits and repeat entries are kept. Every original scheduled departure remains. Geometry is fixed before traffic testing. No accepted capacity change. |
| No teleport, impatience, jam-option repair | Tests disable teleports; no such repair is proposed. This differs from source 300 s removals and limits reproduction claims. |
| Never swap faults, loosen or skip checks | Rejected drawings remain rejected; missing comparisons are labelled unfinished, not PASS. Same-case reproduction is a stricter screen, not proof of cause. |
| Fact labels, unknown stays unknown | Corrected claims that confused a failed implementation with impossibility. Geometry and delay conventions are ASSUMED. No local street claim is VERIFIED. |
| Pass rule and expectation before comparison | PLAN historical; REVIEW_PLAN for this rerun. Same fixed demands and all seeds retained. No favourable-run selection. |
| Every result SOFTWARE TEST, no exam | Repeated in report and evidence; no forecast or traffic observation claimed. |
| One simulation/heavy process, one thread | Sequential subprocesses; SUMO uses one thread, each child has 1190 s timeout. Review rerun likewise sequential. |
| City <=30%, <=20 min per run | Only zero-step city loads with no trips. Demand simulations are local cut-outs. Each SUMO child has <20 min limit. |
| 4000 MB available, shared computer | `free -m` checked before every SUMO trial/load. No process outside this workflow is killed. |
| Runtime/dependencies, no installs/network | Installed Python/SUMO, local C++ library, existing shapely via /opt/pylib. No installs. |
| Plain code/comments/README, no private names | New recorder changes use existing simple dictionaries; README explains terminology. Retained files are checked for private filesystem paths. No model/person attribution is introduced. |
| Pytest each file about a minute | Local test file runs below one minute in observed runs; regression fixtures exercise the identified faults. |
| REPORT commands/output/uncertainty/wrong brief | Corrected report separates observed failed trials from unfulfilled requirements. The brief is not proven wrong because this implementation failed. |
| Local commit | Retry actual staging; record output and block if Git remains read-only. Never claim an uncreated commit. |
| Data families/seeds/chance | Inventory uses all thirty N logs; translation includes all fifteen N/D route mornings. Cut-out family and five days/seeds fixed. No conclusion from one or two favourable runs. |
| Own files <400 MB; delete only own | Monitor generated size, retain <2 MB evidence, remove only newly generated .work files. |

## Claim corrections

The former report's wording implied the brief's expectation was wrong. That
was unsupported: the minimum ROOM geometry and a compliant JOINED implementation
were not established. These remain unfinished deliverables. "All tests passed"
means pytest and isolated TODAY paths only; overlap and structural failures are
not passes. The predeclared stopping policy is not completion of TASK points 2–4.
The revised report links this checklist and retains all negative results.
