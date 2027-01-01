# Why building-based trip ends change the software test

> **Chief engineer's summary (1 January 2027).** SOFTWARE TEST; no car-by-car simulation has passed an exam.
> With trips from building to building the simulator lifts 5.7 and 4.2 times as many cars as with trips between main roads (1,667 to 291 and 1,673 to 403 lifts; 15 runs of each kind in each of two learning histories), with the same number of cars and departure times.
> Why: routes are 20 % longer and have twice as many real turns, so cars are in the city longer; some crossings get up to 90 % more planned cars. 63 % of the extra standing is on main roads. Cars do NOT pile up where they start.
> Test with changed ends (18 runs, one learned morning of each history, 3 seeds): moving only the DESTINATIONS to the main road removes 90 and 75 % of the extra lifts, only the STARTS 60 and 49 %, both 55 and 63 %. About half of the extra delay stays in every case. So arriving in side streets matters most for the lifts, but the parts do not add up and single mornings go both ways (24 to 32 lifts, 24 to 188).
> This is no reason to move real destinations to main roads: people do drive to buildings. It says where to look: how cars leave the main road, and where they park.
> The 3-hour limit that first stopped six runs was a limit on computer use, set by the chief engineer, who also extended it, before seeing their results. The code of a case is the same; the review had only added input and budget checks.
> `RECALIBRATION.md` is a proposal. Nothing is fitted; it needs a decision by the owner and the adviser.

Every outcome is a SOFTWARE TEST. No simulation here has passed an exam.
VERIFIED means a calculation from a named file; MAPPED means OpenStreetMap,
without a street visit; REPORTED means a published claim; ASSUMED means a
modelling or comparison choice. Physical access and actual queues stay UNKNOWN.

Read PLAN.md before comparisons. This folder owns its code, notes and small
evidence tables. DECLARATION.md corrects the plan's overstated blinding claim:
published original-day lift counts were already visible before the plan.
Source maps, learned mornings and other project code are read
only. The requested root REPORT.md is the sole exception to that folder scope.

VERIFIED software findings: N uses longer planned street routes and more
turns, and some main model nodes receive much more intended traffic. The
experiments have mixed outcomes, including sharply worse repeats; they do
not identify one unique cause or a physically justified replacement rule.
See RESULTS.md, CHANGES.md and the no-run design in RECALIBRATION.md.

VERIFIED completion: sixty supplied runs audited; twelve mixtures and one
exact replay completed at the first computing cap; the six missing repeats
were run later by finish.py. All eighteen planned mixtures now exist.
No check was relaxed and no map or endpoint repair was accepted.
REVIEW.md audits every task and work-rule requirement. The review adds input,
checkpoint and restart safeguards; its test output is evidence/review/pytest.txt.

A route is a list of directed street pieces. A turn joins two pieces; a
straight continuation is not counted as a turning movement. An internal lane
is a path inside a junction. A lift is SUMO removing a stuck or colliding car.
A seed fixes the simulator's random choices. Learned days share history, so
neither successive days nor three seed repeats are independent observations.
A controlled mixture changes one side of a trip while keeping its car and
departure time. It is a diagnostic, not a proposed change to real journeys.
A fingerprint is a file checksum used to detect changed inputs. A checkpoint
is a completed result saved before continuing. A censored trip has an unknown
normal finish because it is unfinished, removed or lifted. Model priority
is the converter's give-way ordering, not a verified street sign.
The lifts column counts events; lifted_cars counts distinct car IDs within
one run. The same car may be lifted twice, or appear again in another morning.
ASSUMED main-node convention: the downstream end of a tertiary-or-higher
model street. Several model nodes may belong to one physical crossing;
planned node visits are not measured junction capacity or hourly passage.

## Files and repeat commands

VERIFIED source readers and checks are in common.py. study.py measures the
supplied mornings; mixtures.py runs sequential controlled route changes;
summarize.py produces small tables. sources.py audits mapped-tag coverage.
access_audit.py separates minor approaches from main-road yielding turns,
finds N-only short-edge exposure and extends the main-junction inventory;
its additional rules were written in ACCESS_PLAN.md before its comparisons.
CHANGES.md separates possible evidence-based corrections from unknowns.
RECALIBRATION.md is a training-only design with no fit or exam run.
RESULTS.md gives observations and limits. evidence/README.md defines tables.

Run from the repository root with the supplied read-only data location:

```sh
export DATA=/home/lane/data
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/pylib
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export NUMBA_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 ARROW_NUM_THREADS=1
python3 -u city/micro/demand/building_gap/study.py --data "$DATA"
python3 city/micro/demand/building_gap/sources.py --data "$DATA"
python3 -u city/micro/demand/building_gap/access_audit.py --data "$DATA"
python3 -u city/micro/demand/building_gap/mixtures.py --data "$DATA" --analysis-seconds 2100
python3 city/micro/demand/building_gap/summarize.py
mkdir -p city/micro/demand/building_gap/.work
python3 -m pytest -q -p no:cacheprovider --basetemp city/micro/demand/building_gap/.work/pytest city/micro/demand/building_gap/test_building_gap.py
```

ASSUMED 2,100 seconds in the mixture command is a conservative computing
reservation for source analysis and its earlier failed attempts, not an
assertion that analysis took exactly thirty-five minutes. COMPUTING.md
records this resource amendment before controlled simulations. The remaining
budget is for simulations, with up to 1,190 seconds reserved before each start
and a shorter cap if necessary to stay inside the three-hour total.
A stopped process consumes that reservation; a completed process replaces
it with its measured duration. The ledger survives a restart. Completed
records are retained only when commands and fingerprints match; changed
inputs block continuation. Do not delete the ledger to gain computing time.
The review preserves the original code in evidence/review/ so historical
fingerprints remain meaningful. Current code must refuse those older records,
not rewrite their fingerprints. An exhausted restart now stops before opening
the network or preparing routes. The analysis reservation must be at least
2,100 seconds and the saved counter must be finite and nonnegative.
This counter is bookkeeping, not independent proof of all historical computing:
analysis was reserved rather than fully timed, and some overhead was uncounted.
Each simulation has one thread, the unchanged source horizon and removal
policy, a 1,190-second timeout, all 26,352 cars, and a 4,000 MB memory gate.
Large generated routes and outputs are removed after their evidence is
durable. Temporary files stay below 400 MB, retained evidence below 2 MB.
Saving now syncs the completed file and its parent directory after replacement.
Sync asks the operating system to persist a write; no physical power-cut test
was performed. Demand containing flows, stops, extra route settings or other
content the writer cannot preserve is rejected instead of silently discarded.
All twenty supplied route files pass this stricter shape check. The light
review command is python3 city/micro/demand/building_gap/review_checks.py
--data "$DATA" (one command, from the repository root). It rereads source
routes and logs; it does not rerun SUMO or reparse every trip record.

## Reading delay and shares

ASSUMED as in compare/measures.py: a car's observed delay is SUMO timeLoss
plus waiting to enter. A car that never entered contributes all the time
since its scheduled departure. Lifted, unfinished or otherwise removed cars
also have an upper bound equal to all available time up to the cutoff.
Divide summed bounds by EVERY scheduled car. These are bounds within the
5399-second observation window, not bounds on eventual completion delay.
timeLoss is relative to the simulator driver's desired speed; it is not
measured street delay. desired_drive_s is observed duration minus timeLoss,
and helps separate the simulator's ideal driving component from its delay.
It is not a counterfactual trip on an empty city.

ASSUMED standing delay here means cumulative SUMO waitingTime. Several short
stops can add to 300 seconds, so it cannot count distinct cars stopped for
five continuous minutes. The source lacks the per-step traces for that
count. Source edge waiting is a different aggregate and is not forced to
equal trip waiting; report its location shares separately. Planned external
distance uses endpoint positions and omits internal junction paths. Actual
routeLength includes simulated travel, but censored/lifted trips complicate
its interpretation. Neither is substituted for the other.
The insertion_s column sums nonnegative recorded departDelay. These source
files include never-entered waiting there too; a different SUMO file may use
a negative placeholder. Only the full delay bounds guarantee inclusion of
all outside waiting, with never-entered cars also counted separately.

ASSUMED outcome shares are associated car groups or model location groups,
not causal fractions. A car can have a longer route, more minor entries and
a short-link visit at once. N>D labels use the same car membership in both
arms; other bins describe each arm's own exposure. Six departure bins form
a complete partition, while other groups overlap. Learned days share their
history; no confidence range treats the fifteen repeats as independent.
The controlled tests use two route mornings and cannot meet the owner's
twenty-independent-morning acceptance rule. Every failure and null remains
visible, and no endpoint rule is selected for making traffic flow better.
