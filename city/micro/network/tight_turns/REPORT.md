# Tight turns: review report

SOFTWARE TEST only. No microscopic city simulation here has passed an exam.
Collisions are faults in the model drawing or its handling, never a forecast of
street accidents. Work is confined to `city/micro/network/tight_turns/` and this
report. The runner owns the local commit; `.git` remains read only.

VERIFIED recorded outcome (`summary.json`, `review_pytest_output.txt`): 7,560 primary
runs complete; all 3,780 no-turn controls finish with zero collisions; all
43 pytest tests pass in the review rerun (review_pytest_output.txt). Both named waiting alternatives fail the safety rule.
There is no demonstrated repair benefit at the only crossing where changed
alternatives pass, because its baseline already passes. The endpoint move and
case 17's independent direction-s encounter remain unavailable for the reasons below.

VERIFIED review finding: compliance with the original brief is PARTIAL, not a
completed physical classification or exhaustive mechanism inventory. The full
requirement-by-requirement audit is in
`city/micro/network/tight_turns/REVIEW.md`. The numerical primary observations
remain valid as recorded SOFTWARE TESTS under their stated assumptions.

## What was built

VERIFIED (scripts and saved files): a passenger-turn inventory, deterministic
20-turn sample plus the named case, 21 one-crossing laboratories, two narrowly
scoped waiting alternatives, no-turn controls, independent car-body checks,
resumable per-run records, a main-street exposure register, and pytest proofs.
No city simulation, city map, turn deletion, route reduction, installation,
network access or git remote was used.

MAPPED means OpenStreetMap-derived v25p geometry; VERIFIED means the named file
or test supports a statement; ASSUMED means a study choice; REPORTED means a
report claim. Street permission, current kerbs, physical street identity across
different edge ids and actual lane choices are UNKNOWN.

## Inventory

VERIFIED (`inventory_summary.json`, v25p routes): 87,841 assigned modelled
vehicles, 211,110 passenger lane connections. SUMO direction `t`: 12,451 lane
connections, 7,798 with used edge pairs, 36,141 distinct edge-pair occurrences.
These are counted only, not repaired or tested as tight-turn candidates.

VERIFIED counts of MAPPED geometry under the written definition:

| Screen | Lane connections | Used lane connections | Distinct route occurrences | Touch a main road |
|---|---:|---:|---:|---:|
| b: heading >=150 degrees, sideways <8 m | 2,233 | 370 | 3,624 | 365 |
| c: heading >=150 degrees, sideways >=8 m | 1,998 | 261 | 1,918 | 288 |

ASSUMED: headings use the incoming lane's last nonzero segment and the outgoing
lane's first. Main roads are exactly trunk/primary/secondary/tertiary types,
excluding link types. Route occurrences count edge pairs once per occurrence;
they are not observed lane use. Three kind-b edge pairs each have two lane
rows; two of these pairs are used. There are 2,230 distinct kind-b edge pairs,
368 of them used (370 used lane rows). Kind c is a room screen, not proof
that a manoeuvre fits. Different edge ids do not prove different real streets.

ASSUMED car body: 5 m long, 1.8 m wide. Kerb turning diameters 9, 10, 11 and
12 m give approximate centre radii 3.6, 4.1, 4.6 and 5.1 m. The geometric screen
uses the smaller of the internal three-point radius and the upper bound
`path length / heading change in radians` for the smallest joinable radius.
This bound assumes steering between the two lane headings happens inside the
stored internal path; it is a necessary condition, not a swept-car solution.

| Assumed diameter | b below the radius screen | c below the radius screen |
|---|---:|---:|
| 9 m | 2,175 | 264 |
| 10 m | 2,188 | 471 |
| 11 m | 2,202 | 662 |
| 12 m | 2,207 | 1,086 |

VERIFIED (`diameter_sensitivity.csv`): restricting b to its 370 used lane
rows gives 353/354/358/362 below the respective 9/10/11/12 m screens. This
remains a conditional drawing check, not a conclusion about real turns.

## Complete isolated grid

VERIFIED (`results.csv`, `gap_results.csv`, `summary.json`): 21 cases x three
variants x three gaps x 20 seeds x turn/control = 7,560 runs. All scheduled
cars finish. Turning runs have 191 detector events in 191 runs, and 1,146 runs
with sampled body overlap. No-turn controls have zero detector events.
Each case/variant has 60 turning runs and 60 controls. Gaps are paired under
the same twenty seeds; these are not sixty independent morning forecasts.

VERIFIED baseline results below. Collision columns are base / earlier wait /
before entry. Body-overlap counts happen to be identical across all three
variants. Delays are seconds per scheduled laboratory vehicle, including the
through cars, with waiting to enter and delay on the road reported separately.
Every variant's two delay means and clearance range are in `results.csv`.

| Case | Junction | Collision events B/M/P | Body-overlap runs in each variant /60 | Base waiting to enter (departDelay) | Base delay on road (timeLoss) | Base clearance min-max s |
|---|---|---:|---:|---:|---:|---:|
| 0 | 10000000135248 | 0/0/0 | 0 | 7.563 | 5.637 | 4.6-4.8 |
| 1 | 10000000024458 | 0/0/0 | 0 | 6.561 | 11.378 | 4.4-4.6 |
| 2 | 10000000076878 | 0/0/0 | 0 | 6.561 | 3.208 | 3.8-3.8 |
| 3 | 10000000055786 | 0/0/0 | 0 | 7.232 | 5.585 | 3.4-3.6 |
| 4 | 8730563271 | 0/0/0 | 60 | 0.000 | 0.257 | 2.8-3.0 |
| 5 | 11402043934 | 0/0/0 | 0 | 0.000 | 2.703 | 48.0-50.4 |
| 6 | 2495968805 | 0/0/0 | 0 | 6.563 | 3.771 | 3.2-3.2 |
| 7 | 6091577463 | 0/0/0 | 0 | 0.000 | 1.545 | 2.8-3.8 |
| 8 | 2098664841 | 0/0/0 | 20 | 0.000 | 0.246 | 2.4-2.4 |
| 9 | 10000000171443 | 0/0/0 | 0 | 8.159 | 8.881 | 4.2-4.4 |
| 10 | 10000000199101 | 0/0/0 | 0 | 2.670 | 2.275 | 3.0-3.2 |
| 11 | 10000000021248 | 0/0/0 | 40 | 2.670 | 4.552 | 3.6-3.8 |
| 12 | cluster_10000000107076_10000000107077 | 0/0/0 | 20 | 7.068 | 4.932 | 1.4-1.6 (57/60) |
| 13 | 2086205361 | 0/0/0 | 41 | 0.000357 | 10.008 | 2.6-2.8 |
| 14 | 2088585084 | 0/0/0 | 0 | 6.563 | 3.616 | 3.4-3.4 |
| 15 | 10000000166471 | 0/0/0 | 0 | 2.925 | 3.982 | 3.4-3.6 |
| 16 | 2088584676 | 17/17/17 | 60 | 6.563 | 4.748 | 2.6-2.6 |
| 17 (following only) | 10000000048656 | 0/0/0 | 0 | 7.941 | 3.250 | 4.0-4.2 |
| 18 | 11402037918 | 0/0/0 | 60 | 0.000 | 2.720 | 4.6-4.8 |
| 19 | 10000000107686 | 0/0/0 | 21 | 6.562 | 3.259 | 5.2-5.4 |
| 20 (named) | 13912743044 | 60/60/20 | 60 | 0.000 | 1.902 | 5.6-47.8 |

VERIFIED: 36 case/variant rows meet all recorded gates, including three
following-only rows for case 17. Thirty-three passing rows have independent
incoming through traffic. Most alternatives are explicitly NOT APPLICABLE
and unchanged, not successful repairs. Only case 5's two changed alternatives
pass; its baseline passes too. No repair is selected by delay, flow or this null
comparison. Even a clean software run does not establish a steerable real path.

VERIFIED additional measurement (`clearance_summary.json`): case 12's internal
path is 0.8 m long; the 0.2 s grid misses three entry/clearance observations
per unchanged variant. They remain UNKNOWN. Its separate 0.05 s baseline grid
has 120 runs, all cars finished, zero control collisions, and all 60 turning
clearances observed at 1.4 s. Twenty turning runs still have body overlap and
none has a SUMO collision event. This finer integration step does not replace
the primary safety verdict. All other primary turning clearances are observed.

## Named crossing and mechanism

MAPPED (`inventory_summary.json`, `named_map_evidence.json`): crossing
`13912743044`, 47.8870054 N, 106.9162147 E. Turn
`-1526720477~4_0 -> 1000000016535#1_0`: heading change 178.8545 degrees,
sideways 4.6941 m, lengthwise 0.3956 m, stored internal length 4.71 m.
VERIFIED route uses: 31. No light is assigned to this connection in v25p.

MAPPED: the internal triple-point radius is 757.5784 m because the internal
line is almost straight across the gap. Its entry/exit heading jumps are
85.0683/93.6080 degrees. Its length/heading radius bound is only 1.5091 m.
Thus it cannot join the prescribed headings in one forward move *within this
stored path* for any of the assumed 9-12 m circles. What a car can do using
actual street space is UNKNOWN; no permission or ban is inferred.

VERIFIED (`laboratories.json`, request table): through request 1, internal lane
`:13912743044_1_0`, has turn request 11 among its foes: bit 11 is **1** in
`foes="100100110000"`. Turn request 11 yields to through request 1: bit 1 is
**1** in `response="000000000011"`; its continuation bit is 1. This is not a
missing-foe-entry explanation.

VERIFIED (`named_diagnosis.json`, 20 seeds x 3 gaps per variant):

| Case | Collision events | Runs with standing car/body overlap | Runs with any body overlap |
|---|---:|---:|---:|
| Base | 60 | 40 | 60 |
| Earlier waiting point (0.7 m) | 60 | 0 | 60 |
| Wait before entry, same turn | 20 | 0 | 60 |

VERIFIED: all named no-turn controls have zero collisions and finish all cars.
All named turning runs finish. Both attempted repairs fail the unchanged
safety rule. Every detected named collision occurs while the turn is moving,
not while stopped; stopped body overlaps and detector collision events are
distinct measurements. Waiting before entry also has body overlaps in 40
runs with no detector event. Neither delays nor flow are used to rank anything.

VERIFIED named cut-out timing (`results.csv`); all means include through cars:

| Variant | Waiting to enter: departDelay mean s | Delay on road: timeLoss mean s | Internal clearance min / median / max s |
|---|---:|---:|---:|
| Base | 0.000000 | 1.901911 | 5.6 / 45.8 / 47.8 |
| Earlier waiting | 0.000000 | 1.915437 | 5.8 / 45.8 / 47.8 |
| Before entry | 0.000000 | 1.089723 | 2.4 / 2.6 / 3.2 |

VERIFIED: before-entry waiting happens on the incoming road and is included in
timeLoss; it is outside the internal-clearance clock. It is not departDelay.
The clearance figures therefore must not be interpreted as trip-time benefits.
The no-turn controls' waiting-to-enter means are zero; their road-delay means
are 0.150566 / 0.150566 / 0.150547 s for base / earlier / before.

VERIFIED (`minimal_evidence.json`): a hand-written crossing with only two
movements, explicit mutual foe bits and an unsafe internal waiting point gives
23 collision events and 46 stopped-overlap frames. Its no-turn control gives
zero. Earlier waiting and waiting before entry each give zero collision and
zero stopped-overlap frames in that fixture. All cars finish.

VERIFIED (`narrow_evidence.json`): a second hand-written two-movement fixture
with the narrow path and close outgoing roads reproduces the named pattern.
At gaps 2/4/8 s, baseline collision counts are 1/1/1, earlier-wait counts 1/1/1,
and before-entry counts 1/0/0. Body overlap remains in all nine turning runs.
All controls give zero, and all cars finish.

VERIFIED (`boundary_evidence.json`): keeping the joined through centreline,
total length, speeds and request bits fixed, but extending its internal
designation by 10 m, changes before-entry collision counts 1/0/0 to 0/0/0.
Body overlap frames change 2/4/4 to 0/0/3. ASSUMED interpretation: the boundary bookkeeping contributes to conflict
handling. VERIFIED: the experiment changes collision timing with the joined
centreline held within a 1e-6 m tolerance; it does not identify the engine
algorithm. Rectangle-overlap frames without detector events are disagreements,
not proof of a particular detector omission or of overlap on external roads.
Those locations were not retained for no-event moving-overlap frames. This diagnostic is **not a candidate repair**:
it changes a different road's internal boundary and fails the candidate scope.
UNKNOWN: the precise source-level gap-acceptance algorithm; no engine source
trace or engine patch was made.

VERIFIED (`other_path_waiting_checks.csv`): the five changed waiting variants
were also checked against every other passenger path at their crossing.
Case 4's before-entry option increases one independent lane-ribbon intrusion;
it is rejected for that regression as well. Cases 5 and 20 have no increased
independent intrusions in either changed option. Same incoming-lane paths are
labelled as following traffic. Actual conflicts with untested movements remain
UNKNOWN; this check does not certify the candidates for a city map.

## Main-street register and map evidence

VERIFIED (`main_street_exposures.csv`): 5,628 passenger non-t split movements
were screened at nodes with main-road straight connections. Excluding 5,516
same-incoming-lane pairs (ASSUMED protected by car following) leaves 1,657 geometric
intrusions at 900 crossings, involving 1,461 turn lane connections. Of all 1,657 pairs, 18 are
kind b, 86 kind c and 1,553 other non-t turns. Separately, 601 of the 1,657
also intersect the assumed 1.8 m-wide through-car centreline sweep. These are screening hits, not
1,657 proven collisions. Uses are sorted descending; repeated through lanes
can repeat a turn's edge-pair count and must not be added as distinct demand.

VERIFIED (`main_street_tight_candidates.csv`): all 365 kind-b main-road rows
are listed separately, including turns without internal waiting points.
Collision occurrence and street permission remain UNKNOWN unless tested.

MAPPED (`named_map_evidence.json`): the named target is stored as
`highway.residential`, although the brief calls it a service lane. The supplied
service and incoming-street reference lines do not intersect; minimum distance
is 1.59555 m. Reference lines are not kerbs. This two-reference-line inspection did not establish a replacement
endpoint. It is not an exhaustive map-support investigation. The conditional
endpoint repair is NOT TESTED and that part of the brief remains incomplete. No endpoint or other city road was moved on speculation.

## Corrections and limits

VERIFIED: the brief's approximate 2,166 / 416 / 3,769 / 381 counts were not
reproduced: this explicit definition gives 2,233 / 370 / 3,624 / 365. The rough
count's exact method is UNKNOWN; no threshold was changed to match it.
The referenced `network/close_pairs` folder is absent; the existing
`junction_repair` documentation and close-turn tests supplied the scope checks.

VERIFIED measurement corrections, retained rather than hidden: the original
18 named pilot runs used a local-tangent waiting-body estimate; the named FCD sample disagreed with a local tangent. Static checks then used
an ASSUMED chord over the car length, checked at one named position rather
than validated as SUMO's general heading algorithm. The 100 s boundary pilot truncated
low-speed trips. The next pilot revealed closest through paths could share an
incoming lane. `PLAN.md` records corrections before the replacement grid;
`pilot_runs`, `horizon_pilot_runs`, `selection_pilot_runs` retain the evidence.
No collision or completion gate was weakened, and no trips were removed.

VERIFIED implementation correction: an explicit `xml-validation=never` option
and missing laboratory location metadata were found during review. These were
errors. The 3,022 interrupted records are retained in `validation_pilot_runs`,
excluded from the final grid. Original location metadata was restored, all 63
maps and 126 generated demand files passed the installed schemas offline, and
the full final grid uses local runtime schema validation. All named counts
were reproduced after this correction. The six invented base/move/before
fixture maps also pass the installed schemas. No network schema is fetched.

ASSUMED final experiment: 20 seeds 61001-61020, scheduled gaps 2/4/8 s, turn
departure 12 s, through departures 0..58 s, 0.2 s sampling, identical demand
across variants. End time is ceil(120 + both routes' free travel times), fixed
from lengths/speeds. Outer dead ends are extended to at least 150 m; all inner
drawings and other rules are preserved. Case 17 has no independent SUMO
straight connection; its following-traffic test is explicitly labelled and is
not evidence about an independent through encounter. The other 20 have
independent incoming through lanes. No sample replacement was made.

VERIFIED (`sumolib/net/__init__.py`, installed reader, line 982): missing lane
widths default to 3.2 m in the geometry calculation. Actual street widths are
UNKNOWN. This is separate from the ASSUMED 1.8 m car body width.

UNKNOWN: real kerbs, wheelbase, legal turns, real use, unsampled demand/gaps,
continuous motion between the 0.2 s records, and city consequences. The car
rectangle check and SUMO detector use different geometric representations;
disagreement is retained. A successful laboratory result could not authorize
a city map or a ban. The owner decides what movements exist on the street.

## Exact commands and final checks

VERIFIED file guide:

| Files | Purpose |
|---|---|
| `PLAN.md`, `README.md` in the study folder | Assumptions, pre-run rules, beginner guide |
| `inventory.py`, `inventory.csv`, `inventory_summary.json`, `diameter_sensitivity.csv` | Lane-by-lane geometry, permissions, route uses and car-size sensitivity |
| `laboratory.py`, `sample.json`, `laboratories.json`, `maps/*.net.xml` | The fixed sample, original crossing copies and waiting alternatives |
| `run_tests.py`, `runs/*.json`, `results.csv`, `gap_results.csv`, `summary.json` | Resumable final grid, detector events, body checks, entry/road delays and clearance |
| `exposures.py`, `main_street_exposures.csv`, `main_street_tight_candidates.csv` | Sorted main-street screening registers, with UNKNOWNs |
| `map_evidence.py`, `named_map_evidence.json`, `diagnose_named.py`, `named_diagnosis.json` | Named map evidence and detector/body disagreements |
| `audit_waiting.py`, `other_path_waiting_checks.csv`, `waiting_audit.json` | All-other-path standing-body regression checks |
| Seven `test_*.py` files, `*_evidence.json`, `evidence.py` | Unit checks, tiny examples, per-run persisted evidence |
| `validate_inputs.py`, `schema_proof.json`, `verify.py`, `proof.json` | Offline schemas, direct source comparison and fingerprints |
| `clearance_check.py`, `clearance_runs/*.json`, `clearance_summary.json` | Separate fine-step short-path measurement |
| Four pilot folders, `*_output.txt` | Retained earlier diagnostics and captured console output |

VERIFIED exact commands, from the project root. Redirected output is retained
in the named study-folder text files; the inventory, exposure, map-evidence,
sensitivity and waiting-audit numbers above come from those actual outputs.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/inventory.py > city/micro/network/tight_turns/inventory_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/laboratory.py > city/micro/network/tight_turns/build_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/exposures.py > city/micro/network/tight_turns/exposure_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/map_evidence.py > city/micro/network/tight_turns/map_evidence_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/sensitivity.py > city/micro/network/tight_turns/sensitivity_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/audit_waiting.py > city/micro/network/tight_turns/waiting_audit_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/validate_inputs.py
```

Actual schema-check output:

```text
VERIFIED local schemas: 63 maps, 126 demand files, 6 fixture maps
```

VERIFIED primary grid commands and their final console lines (`run_output.txt`):

```sh
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/run_tests.py --cases 20 > city/micro/network/tight_turns/run_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/run_tests.py >> city/micro/network/tight_turns/run_output.txt
```

```text
finished: saved 360, resumed 0
finished: saved 7200, resumed 360
```

VERIFIED separate clearance, diagnosis, aggregate and direct-source commands:

```sh
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/clearance_check.py > city/micro/network/tight_turns/clearance_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/diagnose_named.py > city/micro/network/tight_turns/named_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/summarize.py > city/micro/network/tight_turns/summary_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/verify.py > city/micro/network/tight_turns/verify_output.txt
```

Actual clearance console line: `fine-step saved 120, resumed 0`.
Actual aggregate fields include `"runs": 7560`, `"complete_grid": true`,
`"failed_control_runs": 0`, `"turn_collisions": 191`.
Actual direct-source fields include `"original_inner_crossings_match": 21`,
`"variant_structural_gates_pass": 63`, and
`"true_t_full_path_passenger_permissions_checked": 12451`.
Both source fingerprint checks are true. The unchanged source SHA-256 values:

```text
v25p working.net.xml.gz b27c167118296daff6fc823f100be49a7db87582e24b244fce7c95d42532a598
v25p routes.rou.xml     dbfc6db417af8f32627b9dac774141d5e50c0b513baf518066445f8dcba0ebdf
```

VERIFIED original handover pytest command and output (`pytest_output.txt`);
the later complete rerun is recorded in the review below:

```sh
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 SUMO_HOME=/usr/local/lib/python3.13/site-packages/sumo python3 -m pytest -q --basetemp=city/micro/network/tight_turns/work/pytest_tmp -o cache_dir=city/micro/network/tight_turns/work/pytest_cache city/micro/network/tight_turns > city/micro/network/tight_turns/pytest_output.txt
```

```text
........................................                                 [100%]
40 passed in 6.72s
```

VERIFIED: the tests check the full 7,560-key grid, maps/routes/code fingerprints,
local schema coverage, control collision/completion gates, stale-record refusal,
all other paths and request bits, unchanged target speeds/widths, smallest
examples and the 120-run fine-step coverage. Each test file is below a minute;
the original whole suite took 6.72 s. Tests rerun the tiny proofs, not the primary grid.

VERIFIED resume command and actual output (`resume_output.txt`):

```sh
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/run_tests.py --cases 20 --seeds 61001 > city/micro/network/tight_turns/resume_output.txt
```

```text
case 20 base: saved 0, resumed 6
case 20 move: saved 0, resumed 12
case 20 before: saved 0, resumed 18
finished: saved 0, resumed 18
```

VERIFIED resource records: the primary grid's minimum available memory before
a run is 12,111 MB; longest measured run is 0.713 s; fixed simulated end times
range from 160 to 524 s. The fine grid's longest run is 0.583 s. Every simulator
uses one thread and a wall timeout no greater than 1,200 s. Only one simulator
or heavy source-verification process ran at a time. Raw per-step scratch files
are overwritten between runs; metrics, collisions, first stopped intrusions,
collision snapshots, commands and input fingerprints are saved per run.

VERIFIED retained diagnostic record counts: 18 original named pilots,
350 horizon pilots, 875 selection pilots and 3,022 validation pilots. These
4,265 records are excluded from final grid totals. The three early corrections
and the XML validation error are documented in PLAN.md and above, not hidden.

VERIFIED original handover storage/scope commands and output (historical,
not the size or git status after this review):

```sh
du -sb city/micro/network/tight_turns
du -sh city/micro/network/tight_turns
git diff --check
git status --short
```

```text
37035448  city/micro/network/tight_turns
55M       city/micro/network/tight_turns
?? REPORT.md
?? city/micro/network/tight_turns/
```

VERIFIED: `git diff --check` produced no output. A separate Python text check
found no trailing whitespace in the report, study documentation or Python
sources. Only this study's `work/pytest_tmp` and `work/pytest_cache` temporary
directories were removed; all final metrics, proofs, 120 fine-step records and
4,265 pilot records remain. At that handover, logical study size was 37,035,448 bytes and allocated
size was 55 MiB, both below 100 MB. The top-level report is additional small text.
The historical git status reported only the two authorized paths above. No local commit was attempted:
the supplied rule explicitly assigns the read-only `.git` commit to the runner.

## Sceptical review and repairs

VERIFIED changes in this review:

- `gap_results.csv` previously lacked the two separate delay measures. All
  189 rows now have departDelay and timeLoss means and a SOFTWARE TEST label.
  CSV line endings were also corrected after `git diff --check` exposed CRLF
  as trailing whitespace. The complete aggregate values are recomputed from
  saved runs, not inferred from the earlier report.
- Tiny-test records previously lacked the exact command and input hashes.
  `evidence.py` and the three simulation test files now save those after every
  completed tiny run. Primary execution files and map bytes are unchanged;
  their existing fingerprints remain valid.
- `test_review.py` checks all aggregate rows, reproduces the registered random
  sample, and verifies fine-step input/code fingerprints. The original tests
  checked sample membership and fine-step coverage, but not these properties.
- The report no longer calls the geometric b/c screens verified physical
  classifications, the endpoint inspection exhaustive, or the detector
  disagreements a proven external-road collision-check omission. Static chord
  heading is an ASSUMED model checked at one point. A matching rectangle area
  there is not proof of SUMO's general heading algorithm.
- The exposure paragraph was ambiguous: the 18/86/1,553 kind counts partition
  all 1,657 pairs, not the 601 positive sweep-overlap pairs. That is corrected.
  The sorted registers remain screening subsets; moving conflicts at every
  main-road site have not been exhaustively enumerated.
- A full physical-street classification, an independent direction-s encounter
  at case 17, a complete source-level mechanism proof and a comprehensive
  mapped-endpoint investigation remain incomplete. They are not waived gates.
  The different rough inventory count does not itself prove TASK.md wrong.

VERIFIED repeated computations: the inventory console output is byte-identical
to the original output. Local schemas again validate 63 maps, 126 demand files
and six tiny fixture maps. Direct source comparison again passes 21 crossings,
63 variant structural gates and 12,451 full-path passenger U-turn permissions;
both v25p source SHA-256 values are unchanged. Exposure, map evidence, waiting
audit, diameter sensitivity and named diagnosis were regenerated and retain
their reported counts. The original 7,560 simulations were not rerun; all
pytest simulation proofs were rerun. This is a test rerun and evidence review,
not an additional set of independent mornings.

VERIFIED fine-step delay audit (`review_fine_delays.csv`, computed directly
from all 120 clearance records): controls have waiting-to-enter / road-delay
means 6.092642 / 1.318887 s; turning scenarios have 6.331786 / 3.175687 s.
Means include all scheduled laboratory vehicles. These separate entrance and
road measures accompany the reported 1.4 s fine-step clearance, not a ranking.

VERIFIED review commands (same root and environment as above):

```sh
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/summarize.py > city/micro/network/tight_turns/review_summary_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/verify.py > city/micro/network/tight_turns/review_verify_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/validate_inputs.py > city/micro/network/tight_turns/review_schema_output.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/inventory.py > city/micro/network/tight_turns/review_inventory_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/exposures.py > city/micro/network/tight_turns/review_exposure_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/map_evidence.py > city/micro/network/tight_turns/review_map_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/audit_waiting.py > city/micro/network/tight_turns/review_waiting_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/sensitivity.py > city/micro/network/tight_turns/review_sensitivity_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/network/tight_turns/diagnose_named.py > city/micro/network/tight_turns/review_named_output.txt
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 SUMO_HOME=/usr/local/lib/python3.13/site-packages/sumo python3 -m pytest -q --durations=7 --basetemp=city/micro/network/tight_turns/work/pytest_tmp -o cache_dir=city/micro/network/tight_turns/work/pytest_cache city/micro/network/tight_turns > city/micro/network/tight_turns/review_pytest_output.txt
```

Actual full-suite output ends `43 passed in 7.54s`. The slowest call is the
narrow-path test at 2.76 s. The full suite remains below one minute, so each
file is below one minute as required. After the CSV line-ending correction,
the three aggregate/sample/provenance tests passed again: `3 passed in 0.43s`.
Their exact rerun command was:

```sh
PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q --basetemp=city/micro/network/tight_turns/work/pytest_tmp -o cache_dir=city/micro/network/tight_turns/work/pytest_cache city/micro/network/tight_turns/test_review.py > city/micro/network/tight_turns/review_format_output.txt
```

All review changes stay under the two authorized paths. The initial git status
was clean and the earlier handover files were tracked; that output does not
identify who made the earlier commit. No remote was used. No commit was attempted in this turn: AGENTS.md's
later explicit instruction says `.git` is read only and the runner commits;
the generic request to commit is not treated as permission to bypass it.

VERIFIED final review storage check, after removing only the review's own
pytest temporary directories:

```text
du -sb city/micro/network/tight_turns
37157246  city/micro/network/tight_turns
du -sh city/micro/network/tight_turns
55M       city/micro/network/tight_turns
```

`git diff --check` now exits successfully with no output. The review data
remain below the stricter 100 MB limit. All modified and new paths are REPORT.md
or inside the authorized study folder. No physical map or primary execution
code changed, no safety check was weakened, and no city interpretation is made.
