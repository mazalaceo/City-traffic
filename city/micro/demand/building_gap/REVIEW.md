# Sceptical requirement review

> Written before finish.py ran the six missing N_s7 cases; where it says "twelve", "thirteen" or "PARTIAL", see README.md and RESULTS.md.

VERIFIED file/code review and SOFTWARE TEST checks; no simulation has passed
an exam. Sources are named below. This is a review, not independent field
validation. ASSUMED method definitions remain in PLAN.md and ACCESS_PLAN.md.
Historical code and fingerprints are preserved in evidence/review/.

## TASK.md, every requirement

| Requirement | Finding and supporting file |
|---|---|
| Owned folder; required background reading | VERIFIED workflow: only this folder and requested REPORT.md changed. ARCHITECTURE.md and required demand/network documents informed PLAN.md, CHANGES.md and RECALIBRATION.md. Reading is not evidence of physical truth. |
| Known gap, both families, same cars/times | VERIFIED: ten matched route mornings, sixty existing runs; evidence/runs.csv, summary.json. review_checks.py rereads all twenty route schemas/IDs/departures and sixty log fingerprints/lift counts. |
| PLAN first, candidate causes/expectations/pass rule | VERIFIED historical PLAN.md and ACCESS_PLAN.md fingerprints retained. DECLARATION.md corrects the overstated claim that source outcomes were unseen. No newly controlled outcome preceded its rules; this remains an exploratory, unblinded day selection. |
| a: distance and turns, size and both seeds | VERIFIED planned external distance/turns and paired group outcomes in features.csv and groups.csv. PARTIAL: associations, not causal explained shares. |
| b: driven small-street length, minor entries | PARTIAL: planned local distance and refined model minor approaches, both families (access/summary.json). Actual driven distance by class was not measured; physical priority is UNKNOWN. |
| c: same main junctions, volume and shares | VERIFIED planned distinct-car node counts, associated lift/edge-wait proxies and busy-node groups. PARTIAL: not timed passage counts or a physical junction capacity/causal decomposition. |
| d: short/concentrated/near-junction ends and queues | VERIFIED endpoint sizes, both-arm outcome shares, insertion delay and first-edge residence (RESULTS.md, groups.csv). PARTIAL: proxies do not establish exact queues or actual doors. |
| e: divided crossings, short/missing streets, U-turns | VERIFIED exposed-car and lift-location screens (access/summary_groups.csv, RESULTS.md). PARTIAL: N-only shortness is not a fault; missing streets and lawful real access are UNKNOWN, no exhaustive physical fault audit. |
| f: time within hour | VERIFIED six departure cohorts partition all source outcomes; after-hour lift counts and edge-time sums retained. Standing shares are in groups.csv. Actual arrival timing at each junction is not inferred from departure cohorts. |
| Each cause: lifts, standing, unfinished shares | VERIFIED associated group sizes and shares for both families. PARTIAL: overlaps/externalities forbid adding them or calling them causal fractions/upper bounds. Edge standing disagrees with trip standing by 8.9–9.8%; reason UNKNOWN. |
| A few controlled mixtures, same cars/times | VERIFIED one replay and twelve altered cases, 26,352 cars each. PARTIAL: six N_s7 repeats absent. These remove local route portions, not literal N-start/D-end crossovers; not geographically nearest higher-class streets. Zone labels preserved, moved-point geography not screened. |
| Fixed-route/few-morning labels | VERIFIED PLAN.md, outcomes.md and means.md: day 20 of two learned histories, fixed-route diagnostic, repeated seeds dependent. No general conclusion from the three single N_s7 results. |
| Three-hour computing, one at a time, resumable | VERIFIED recorded SUMO sum 8473.438 s, max 733.849 s; ledger stop 10745.32 s with 2100 s analysis reservation. PARTIAL: complete historical analysis/overhead timing is absent; total three-hour compliance cannot be independently certified. No new simulations in review. |
| Say what is unexplained | VERIFIED RESULTS.md and REPORT.md explicitly list causal separation, physical access, missing streets, queues, continuous stands and missing repeats. |
| Q2: evidence, needs, prohibited changes per cause | VERIFIED CHANGES.md has all a–f rows, named mapped tags/coverage, needs and fixed constraints. UNKNOWN building provenance is not labelled MAPPED; parking/gates do not prove access to sampled buildings. No change selected or implemented. |
| Q3: design only, training only | VERIFIED RECALIBRATION.md: sixteen free parameters, fixed total/map/access, observation definitions/objective, grouped validation, stability, freeze list, model.py functions and missing fitting entry point, timed-loading gap, new unopened exam. No training/exam files searched for or fitted. |
| Main-junction load warning, about 50% | REPORTED warning retained in RECALIBRATION.md. VERIFIED learned node-intention increases reach 84.5/87.7% in this sample; this is a different quantity/context, not a disproof or universal replacement for the warning. |
| Plain README, tests, report <=120 lines, evidence <2MB | VERIFIED README.md defines terms. Review tests and size/line checks are recorded in evidence/review/; strict coverage failure retained. REPORT.md corrects completion and computing claims. |

## AGENTS.md, every work rule

| Rule | Review finding |
|---|---|
| Read architecture and touched-folder READMEs; reviewability | VERIFIED workflow, including evidence subfolder READMEs; this review and original-code archives make corrections reviewable. Another engineer must still review. |
| Scope, read-only data, no remotes/push | VERIFIED git status/diff restricted to owned folder and requested report. Input fingerprints retained. No network, install, data write or remote operation used. |
| Missing count/exam files deliberately absent | VERIFIED workflow did not search, reconstruct or ask for them. Design describes future owner-supplied TRAINING only. |
| Never reduce trips/raise capacity/flow-selected assumptions | VERIFIED completed records keep car totals/settings; no map/capacity/demand fit performed. Mixtures are explicitly diagnostics, not accepted repairs. |
| Never teleport/impatience/jam repair or swap faults | VERIFIED source 300 s removal setting retained, not adopted as a repair; adverse and null cases remain visible. No map repair claimed. |
| Never loosen/skip a check | VERIFIED full review pytest output has one unchanged coverage failure and no skips. Added checks strengthen input and restart safety. No xfail or acceptance threshold change. |
| Fact labels and unknowns | VERIFIED docs distinguish file calculations, MAPPED OSM, REPORTED prior claims and ASSUMED definitions. Unknown entrance/priority/building provenance stays unknown. The prior results quoted in RESULTS.md were not rerun. |
| Before comparisons declare rule/expectation | VERIFIED historical plan hashes retained unchanged. Blinding wording corrected in DECLARATION.md, not silently rewritten. No new simulation comparison in review. |
| Software tests only; no passed exam | VERIFIED explicit throughout result/report/design docs; no real traffic calibration/validity claimed. |
| Shared host: one heavy job, one thread, <=30%, <=20 min | VERIFIED thirteen retained records: one thread, 26,352 cars, max 733.849 s; runner was sequential. Visible-SUMO guard is not a global guarantee of no other heavy host work. No city simulation in review; no other process killed. |
| Tools/environment, no network/install | VERIFIED Python/pytest local commands; source-coverage check uses supplied /opt/pylib. Review guards and parsing need no added dependency. |
| Simple code/comments; no private names | VERIFIED scoped source/docs reviewed; README explains added sync/checkpoint/fingerprint terms. Required commands retain the supplied data path; no unrelated private path or person/model name added. |
| Pytest file about one minute maximum | VERIFIED full review file completes in under one second; see pytest.txt. |
| REPORT exact commands/output, uncertainty/brief errors | VERIFIED REPORT.md separates historical outputs from review reruns. Corrects overstated completion and budget assurance; retains parser/setup failures and plan selection correction. |
| Local commit; .git read only, runner commits | VERIFIED no .git write attempted, no workaround. Runner must create local commit; this review cannot claim a commit hash. |
| Four supplied learned families/days, chance interpretation | VERIFIED source audit uses days16–20, +0/1000/2000; no independent-morning claim. D remains development reference, N experiment (DECISIONS.md). |
| Never conclude from one/two runs | VERIFIED single N_s7 cases labelled conditional failures/nulls, not stable effects; no arm passes both-family screen, no repair selected. |
| Own files <400MB; delete only own files | VERIFIED retained-size check; original unstarted route and completed temporary outputs were owned. Historical transient peak not independently reconstructed. |
| Before city start free -m available >=4000MB | VERIFIED all thirteen records include command output; minimum 4756MB. Unit tests cover memory and visible-process blocking. No new start in review. |
| Save each finish; survive sudden stop/resume | PARTIAL: records plus conservative pre-start reservations exist. Review repairs missing parent-directory sync and blocks exhausted startup before map/routes. Tests verify write ordering and unchanged ledger on rejection. Physical power-loss recovery was not tested. |

## Repairs and remaining limits

VERIFIED code repairs: common.save syncs the parent directory after replacing
the record; the route reader refuses unsupported demand instead of dropping
it; mixtures.main blocks exhausted restarts before map loading/route writing,
refuses smaller/nonfinite reservations and corrupt saved counters. All twenty
historical route files pass the stricter shape checks. New tests cover these
failures. The older implementation had no observed lost record or dropped
historical vehicle, but lacked these safeguards.

VERIFIED historical common/mixtures code is archived byte-for-byte and checked
against stored fingerprints. Code changes must block reuse; no old input hash
or outcome was rewritten. Thirteen regenerated summary artifacts were byte
identical. The light review does not rerun original tripinfo parsing, map
construction, city simulations or a physical power cut. Original detailed
temporary controlled outputs were removed; their hashes remain, but hashes
alone cannot reconstruct them. These limits prevent a stronger completion claim.
