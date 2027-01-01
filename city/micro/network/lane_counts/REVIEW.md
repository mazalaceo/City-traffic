HISTORICAL ROUND-1 REVIEW. Current round-2 results are in REPORT.md and README.md.

# Sceptical requirement review

VERIFIED review scope: TASK.md, AGENTS.md, ARCHITECTURE.md, every source file in
this folder, saved tables and run records. Labels describe file evidence, not
street truth. PASS below means the stated engineering requirement only.

| Requirement | Review result and evidence |
| --- | --- |
| TASK 1: all one-way trunk/primary/secondary/tertiary with at least three lanes | PARTIAL: `wide.csv` covers the supplied tagged network; one synthetic segment has UNKNOWN OSM identity and inferred direction. Ordinary absent oneway tags use OSM's two-way default. |
| TASK 1: street, way, place, length, drawn count, original related tags | PASS for known ways: CSV fields and map links; synthetic original tags stay UNKNOWN. |
| TASK 1: objects lacking geometry | VERIFIED `geometry.json`: no inline way geometry, all referenced nodes present. |
| TASK 1: identify own builder defaults | PARTIAL: builder rule is readable, but synthetic numbering alone does not prove per-edge provenance. Former provenance label was too strong and was repaired. |
| TASK 2a: undivided continuation | PARTIAL: direct same-name neighbours only; otherwise UNKNOWN. Does not trace through crossings. |
| TASK 2b: opposing carriageway centre distance | REPAIRED: previous code mixed reference lines and centre lines. Now uses outer lane centres. Pair search is ASSUMED, bounded and same-name only; actual median width remains UNKNOWN. |
| TASK 2c: lane jumps without crossings | MAPPED topology screen includes local-road incidence; short signal approaches separated using an ASSUMED 60 m threshold. |
| TASK 2d: width/turn contradictions | REPAIRED: opposite-direction turn tags no longer flag this direction; unusable width tags remain UNKNOWN. |
| TASK 2: separate signs, no score, three groups | PASS for implemented screen: independent columns and explicit group rules; no observed lane truth implied. |
| TASK 2: only sourced road enters city-text group | PASS: four brief-named ways only. REPORTED excerpt was supplied; original page/current applicability unverified. |
| TASK 2: local-person place/link/question | PASS: `local_questions.csv`; these are questions, not correction evidence. |
| TASK 2: too few lanes | PARTIAL: tags and local increases screened; wider-road/median evidence alone cannot establish missing lanes. Direction filter repaired. |
| TASK 3: two usable candidates | FAIL: both have disconnected geometry. Neither is an acceptable correction. |
| TASK 3: retained lanes and connections at all crossings | ASSUMED rules and movement lists exist; lane-level permission changes on approach 1428339667#1 exceed a strict reading of “no other turn changes”. Not resolved. |
| TASK 3: movement proof | PARTIAL: 91 road-pair keys preserved, not proof of physical/passenger reachability or lane-level permissions. |
| TASK 3: text patch/byte proof | PASS only outside whitelist: archive replay and independent byte proof. Whitelist is not evidence that every internal turn inside it stayed unchanged. |
| TASK 3: last 60 m | ASSUMED model lengths sum to 60; broken transition means functioning four-lane approach is NOT established. |
| TASK 3: load, connections, right of way, lights, free times | FAIL/PARTIAL: fresh guarded zero-step loads have no warnings; fresh static checks fail. Physical conflict proof and physical free times absent. Missing priority tables, missing source roads and negative light indices now reject cleanly. |
| TASK 4: original driver settings | PARTIAL: extractor preserves type/speedFactor/color, origin departPos/departSpeed and final arrivalPos when present; departLane is forced to best. General preservation of every source option is not proved. |
| TASK 4: learned D/N day 016, several matched seeds | HISTORICAL: 30 ledger records; arithmetic and complete seed grid rechecked. These are INVALID comparisons. |
| TASK 4: no city simulation, cut limits | PASS in retained command records; small cut and absent external queues/feedback documented. |
| TASK 4: plan before run; no selecting by better flow | PLAN records source-based four-way scope and expectations. No candidate selected. Final audit corrections postdate historical runs and are not presented as preregistered screening results. |
| TASK: beginner README, tests, report <=120 lines, evidence <2 MB | Fresh pytest and size/line checks recorded; README adds precise limitations. |
| AGENTS: architecture/README, owned scope | Read; current changes confined to owned folder and required root report. Earlier temporary root pytest cache was removed; former universal “everything stayed read only” claim withdrawn. |
| AGENTS: data/control read only, no network/install/remotes/push | No such writes or network operations performed in this review; source inputs only read. |
| AGENTS: sealed counts/private data | Not opened, searched for, reconstructed or requested. |
| AGENTS: no thinning/capacity/jam/teleport repairs | Original plan fixed source-based candidates. No new traffic replays; four guarded zero-step SUMO loads performed. Archived selected-trip claims freshly checked by route occurrence counts. |
| AGENTS: facts classified, unknown explicit, old source dated | REPAIRED provenance and claim wording. MAPPED geometry remains unverified on street; 2024 source retains date. |
| AGENTS: failures/null results; SOFTWARE TEST only | Both candidates remain blocked. Archived numeric results cannot answer real-traffic questions. |
| AGENTS: one heavy process/thread, <=20 min, >=4000 MB before simulation | Commands run sequentially, numerical threads fixed where used; no traffic replay launched. Initial free -m showed 2776 MB available; later 4807 MB allowed four guarded zero-step loads. |
| AGENTS: do not kill others; <=30% city demand | No process killed; no city simulation. |
| AGENTS: restartable, per-run saves, own files <400 MB | Run ledgers saved atomically; temporary regenerated maps cleaned after review. Retained evidence below 2 MB. REPAIRED future signatures fingerprint analysis/helpers and SUMO binary; historical version-1 records remain historical. File and directory writes now flush to disk. |
| AGENTS: simple code, terms explained, no private names | README defines technical terms; no new private source paths or personal/model names added. Existing map street names are required data. |
| AGENTS: pytest file about a minute | All discovered task tests rerun; regression output saved. Existing failures remain failures. |
| AGENTS: report commands/outputs, uncertainties, brief errors | Root REPORT.md corrected; fresh review evidence separated from old run records. No factual error in brief's avenue counts proved. |
| AGENTS: local commit vs read-only .git | BLOCKED by explicit “runner commits; do not get around it”. No git write attempted; runner must commit. |

UNKNOWN remaining work is substantive: reconstruct junction geometry within the
allowed scope, prove physical conflicts and unchanged allowed turns/speeds, load
and drive both safe candidates, then run valid small comparisons. Existing passing
unit tests do not complete those requirements. No simulation gate was waived.
