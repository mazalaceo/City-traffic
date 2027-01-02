# Turns a car cannot make: summary by the chief engineer (2 January 2027)
SOFTWARE TEST. Our car-by-car simulation has passed no exam (`city/results/exam.txt` belongs to the static model only).

**Question.** Why do cars still hit each other in the simulation on the Zaisan ring (crossing 13912743044, 47.88701 N, 106.91621 E)?
**Answer.** The map lets a car turn back into a lane drawn 4.7 m beside its own. The path for that turn is 4.7 m long and changes direction by 179 degrees.
An ordinary car needs a circle of about 9 to 12 m (ASSUMED) and cannot follow that path in one move. Its body covers the through lane while it turns,
and cars driving straight on hit it. SUMO does know that the two movements cross, so a missing rule is *not* the cause: the drawing is.
**Repairs tried.** Waiting earlier: 60 of 60 test runs still have a collision. Waiting before the crossing: 20 of 60. Both FAIL. No repair is accepted.
**City-wide.** 2,233 such lane-to-lane turns, 370 of them used, 3,624 uses by 87,841 modelled trips. In a fixed random sample of 20 used ones, 1 more crossing had collisions
(17 of 60 runs) and 7 more had cars overlapping without SUMO reporting it. So most are harmless in these tests, some are not.
**Next.** Whether cars may or do make the turn on the street is UNKNOWN, a question for a local person. If not, the turn can be removed with `../close_turn/`;
if yes, the service lane must be drawn with room. Nothing in the city map was changed.

**Checked by the chief engineer:** all 43 tests rerun; 90 runs of the named crossing repeated from nothing, all equal; totals of all 7,560 runs and of the inventory recounted, equal.
The 7,560 raw run files, pilots and the two largest tables (55 MB) are not in this repository; `run_tests.py`, `inventory.py`, `exposures.py` make them again. Six tests need them and are left out, with a message, when they are absent.
What the developer could not finish is listed in `REVIEW.md`: moving the lane's end was not tried, and the exact rule inside SUMO is not known.

---

# Tight turns: isolated software tests

VERIFIED (`named_diagnosis.json`): moving the named turn's waiting point does
not remove its moving collisions. Waiting before entry also fails the body
check. Its MAPPED path is too short to join its headings under the ASSUMED car
limits described below.
No city map or turn deletion is produced. Every result is a SOFTWARE TEST,
not traffic in Ulaanbaatar. No microscopic simulation here has passed an exam.

MAPPED = OpenStreetMap-derived geometry. VERIFIED = checked against a named
file or software test. ASSUMED = a study choice. REPORTED = a report claim.
UNKNOWN means no evidence. The original map and routes remain read only.

## What the files mean

- `PLAN.md`: definitions, assumptions and pass rules, including recorded
  measurement corrections. Earlier diagnostic runs remain in the pilot folders.
- `inventory.csv`: one row per passenger lane connection turning at least
  150 degrees, excluding SUMO's `t` U-turns. Those are counted only in
  `inventory_summary.json`. Kind **b** starts less than 8 m sideways from the
  incoming lane; kind **c** starts farther away. Neither label proves that two
  pieces belong to different physical streets, or that a car has enough room.
- `main_street_tight_candidates.csv`: all 365 kind-b rows touching a main road,
  sorted by modelled uses. `main_street_exposures.csv` is a broader waiting-body
  screen: 1,657 turn/through lane pairs at 900 crossings. Same-incoming-lane
  pairs are excluded under an ASSUMED car-following protection, not a proof.
- `sample.json`, `laboratories.json`, `maps/`: the fixed random sample of 20
  used turns plus the named case, their rules, and one-crossing test maps.
  Case 17 has no independent straight connection; its test is following traffic.
- `runs/`, `results.csv`, `gap_results.csv`: individual saved runs and totals.
  Read `variant_status`: an unchanged, inapplicable variant is not a repair.
- `clearance_runs/`: separate 0.05 s measurements for case 12's short path;
  its missing 0.2 s clearance observations stay UNKNOWN in the main results.
- `named_diagnosis.json`, `minimal_evidence.json`, `narrow_evidence.json`,
  `boundary_evidence.json`: body measurements and tiny counterexamples.
- `other_path_waiting_checks.csv`: checks changed waiting bodies against all
  other paths; case 4's before-entry option increases one independent intrusion.
- The top-level `REPORT.md` gives the outcome, exact commands and limitations.

## A few words

A **connection** tells a car which lane it may drive into. An **internal path**
is its line inside a crossing. A **waiting point** divides that line where a
turning car may stop. A **foe bit** is a yes/no entry saying two movements can
conflict; it does not guarantee their whole car bodies stay apart.
A **seed** fixes the simulator's random choices. Each comparison uses 20 seeds
and gaps of 2, 4 and 8 seconds between scheduled through cars, with no-turn controls.

A **radius** measures how tight a curve is. Three almost straight points can
hide abrupt corners where a path joins a road. We report those heading jumps
and a second check: path length divided by heading change in radians bounds
the smallest possible radius. A **radian** is an angle unit (180 degrees is pi).
The assumed 9/10/11/12 m kerb turning circles correspond approximately to
centre radii of 3.6/4.1/4.6/5.1 m for a 1.8 m wide car. Wheelbase and kerbs are
unknown, so this is a drawing screen, not proof about a street manoeuvre.

**Body overlap** means two 5 m by 1.8 m rectangles share area at a recorded
0.2-second sample. **Intrusion** means the turning body enters the through
lane's ribbon, even if no through car is there. `departDelay` is waiting to
enter the map; `timeLoss` is delay on the road. Always read them separately.
The ribbon is a strip around the lane centreline. Missing lane widths use
3.2 m, the installed sumolib reader's default; actual street widths are UNKNOWN.
Clearance time runs from the turning front entering the internal path until
its rear has left it. Results never rank repairs by delay or flow.

## Repeating the work

From the project root, prefix every command below with
`PYTHONPATH=/opt/pylib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`.
For pytest also set
`SUMO_HOME=/usr/local/lib/python3.13/site-packages/sumo` in that prefix.

```sh
python3 city/micro/network/tight_turns/inventory.py
python3 city/micro/network/tight_turns/laboratory.py
python3 city/micro/network/tight_turns/exposures.py
python3 city/micro/network/tight_turns/map_evidence.py
python3 city/micro/network/tight_turns/validate_inputs.py
python3 city/micro/network/tight_turns/sensitivity.py
python3 city/micro/network/tight_turns/audit_waiting.py
python3 city/micro/network/tight_turns/run_tests.py
python3 city/micro/network/tight_turns/clearance_check.py
python3 city/micro/network/tight_turns/diagnose_named.py
python3 city/micro/network/tight_turns/summarize.py
python3 city/micro/network/tight_turns/verify.py
python3 -m pytest -q --basetemp=city/micro/network/tight_turns/work/pytest_tmp -o cache_dir=city/micro/network/tight_turns/work/pytest_cache city/micro/network/tight_turns
```

Run these sequentially. Tests start tiny simulators and take the same process
lock as the comparison runner. The runner waits for 4,000 MB available memory,
uses one thread, saves each finished run, and resumes matching records. It
refuses results whose map, routes, options or execution code changed. Keep old
diagnostics in a separate folder before intentionally changing those inputs.
All 63 maps and 126 demand files also pass the installed XML schemas offline;
runtime schema validation uses local files. A schema is the file format's
rulebook. No schema is fetched from a server.
Only laboratory boundaries are extended; inner roads, lights, turns and other
right-of-way bits are checked unchanged. The endpoint variant was not built. The two-reference-line inspection did not
establish a position; wider map support remains UNKNOWN. See the requirement
audit in REVIEW.md for incomplete parts of the brief.
