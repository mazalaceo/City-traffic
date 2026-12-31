# Automatic checks

These programs look at a SUMO road network, or at a finished simulation, and say what is wrong with it.
*SUMO* is the free traffic simulator we use. A *net file* is its road map.

## The checks
| File | Question it asks |
|---|---|
| `detectors.py` | Which actuated signal links does SUMO say lack a controlling detector? (report only) |
| `signals.py` | Do two traffic-light greens send cars into each other? Is a turn never green? No yellow? |
| `accounting.py` | Are any cars lost? scheduled = entered + waiting outside; entered = finished + still driving + removed |
| `overlaps.py` | Did two cars ever cover the same ground? (also sliding sideways, which SUMO mostly misses) |
| `gridlock.py` | Is there a ring of cars each waiting for the next, so nobody can ever move? |
| `service.py` | Is there a turn that cars need but (almost) none ever get through? |
| `stuck.py` | Is there a car at the front of a queue that never gets going? (also two cars needing each other's lane) |
| `choke.py` | Did a place let many cars through and later far fewer, although cars were waiting? |
| `shortlanes.py` | Map only: where must cars change lane on a very short road? (run by itself, no simulation) |

## Run them
    python3 run_checks.py --net NET --routes ROUTES --run-dir s42 --run-dir s43 --run-dir s44 --simulate

`--simulate` runs SUMO first and records everything into those folders. A *seed* (42, 43, 44 here, ASSUMED)
fixes the simulator's dice, so a run can be repeated. To compare with the unchanged version, add
`--control-dir` (three times) and `--control-net`.

If each seed has its own arrivals, give one `--routes` per `--run-dir`, in the same order
(`--routes r42.xml --run-dir s42 --routes r43.xml --run-dir s43 ...`). A single `--routes` is shared by all runs.

Answers: **PASS**, **FAIL**, or **INCONCLUSIVE** ("I cannot tell", which is not a pass). **INSPECT** means a
person must look. The program's exit code is 0, 1 or 2 in the same order. **ALERT** lines never decide.

Traffic lights only:

    python3 signals.py check NET
    python3 signals.py fix NET NEW_NET --tl LIGHT_ID      # writes a copy; only 'G' becomes 'g'

`G` means "go, you have priority"; `g` means "go, but give way". SUMO does not make a `G` car give way.
**Do not rely on SUMO to warn you.** In one of our test networks (T1) turns that had to give way carried
`G` and SUMO gave no warning at all. Run `signals.py` on every net with lights.

## The overlap check
Every car is drawn as a rectangle with its own type's length and width, at every recorded step, and compared
with its neighbours. SUMO's own collision list is read too. The answer says for each pair how **deep** the
overlap was (how far one car would have to be pushed to stop it), and splits the pairs into:
- **lane-change clip**: one of the two cars was changing lane within 3 s (ASSUMED);
- **other**: anything else, the more worrying kind;
- **seen by SUMO only**: in SUMO's list but not found on the recorded positions.

On one Central Post Office seed with 3 s sliding lane changes: 152 pairs (151 clips, 1 other, deepest 2.08 m)
where SUMO reported none. SUMO does report some such cases, so keep both sources.

**What time steps can miss.** A fast car can pass through another between two recorded moments. The check also
moves each pair in straight lines between steps; pairs found only that way are listed separately and give
INCONCLUSIVE, not FAIL, because those positions were never recorded. This cannot see: anything between steps
more than 1 s apart, a car's true path inside a curve, a car that SUMO moved a whole lane at once, or a car
in its first or last step. Touching by less than 5 cm is ignored (ASSUMED).

## The stuck-car check
A long queue that still moves is a **result**. A queue whose front never moves is a **fault** (FAIL).
A car "stands" while it has not moved on by 2 m. A **long** wait is 3 signal cycles and at least 300 s
(PROVISIONAL, ASSUMED numbers, like all in `stuck.py`). At the end of the run each long-standing car is followed
to the front of its queue. The report names the **first** such place: time, cars, the reason if it can be
known, and how many cars are queued behind.
- **lane-swap lock**: cars side by side, each needing the other's lane. The ring check (`gridlock.py`) cannot see it.
- **front never moves**: needs another lane / waits on a give-way / way out full / red / unknown.
- **ALERT, not a fault**: a long wait at the front that ended (for example many minutes on a give-way green), and
  cars stuck behind a front that does still move, very slowly.

Read the ALERT lines even on a PASS. It cannot judge cars that stopped less than one long wait before the run
ended. With a late recording start, entry on a later road is unknown unless the previous
road's exit time was recorded. Exit times up to the first look distinguish
repeated visits to the same road. A known entry sorts ahead of an unknown one for tied starts.

## Slow strangling
    python3 choke.py --net NET --routes ROUTES --run-dir s42

`stuck.py` sees queues that never move; `choke.py` sees queues that move far more slowly than before. It first
finds road entries and light approaches that lost flow (ALERT at 30 % fewer cars, FAIL level at 50 % fewer for
15 minutes; PROVISIONAL, ASSUMED). Then it follows the hold-up to its **bottleneck** (the last held-up road
before a free one) and judges the bottleneck's own flow:

| Answer | Means | Verdict |
|---|---|---|
| bottleneck lost flow | the bottleneck itself passes far fewer cars, with cars waiting | FAIL |
| spillback | the bottleneck works as before; the queue behind it just got long | ALERT |
| no way out | no free road ahead: a circle, or held up to where the cars' trips end | FAIL |
| unclear | the bottleneck could not be judged | INCONCLUSIVE |

(The last three rows are only ALERT when the loss was small.) No queue anywhere for 5 minutes: PASS, "no lasting
queues".

**The bottleneck step was added after seeing the first results.** A long road that is only filling up lets fewer
and fewer cars *in* while the light at its end works steadily, so judging the road entry alone called a healthy
overloaded road a fault. The same day the rule for very short roads was added (a 12 m piece cannot hold 2 waiting
cars per lane), because without it the walk stopped one piece before a give-way. The limits did not change.

`run_checks.py` runs it too. A run with queues but too short to compare them (under about 25 minutes) comes out
INCONCLUSIVE, so simulate longer than that.
Read a FAIL at a **give-way** with care: it also happens when the road it gives way to got busier. The report
then adds how many cars went through the merge altogether.
Falling demand does not count. It is fast when SUMO ran with `--vehroute-output.exit-times true`, else it reads
the position file. It cannot see a place that was choked from the start, or a good level that passed before any
queue had formed.

## Short roads (map only)
    python3 shortlanes.py NET --csv worst.csv

Lists short roads (under 15 m, ASSUMED) where the lane-to-lane connections force a lane change, ranked by changes
per metre, with coordinates. They are places to **look at**, not proven faults. U-turns are left out. It does not
see a car that must pick its lane early because the next road is very short; `stuck.py` does.

## What a run folder must hold
`runfiles.sumo_options()` gives the SUMO options that write all of it. If something is missing, the check that
needs it says INCONCLUSIVE. If you start SUMO yourself, the positions need
`--fcd-output.attributes x,y,angle,speed,pos,lane` (every second or more often), and the trip and route outputs
need `write-unfinished true`.

## Reading the repaired checks

VERIFIED against the named programs and the small SOFTWARE TESTS in
`tests/test_recordings.py`, `../audit/test_checks.py` and the waiting records
case in `../audit/test_learn.py`. These checks do not establish street conditions.

* `run_checks.py` has three seeds for `--simulate`. Give distinct folders,
  at most three. An empty set of results cannot pass. `signals.py` reports
  a missing program as an error. Include the plan in the net being checked
  if SUMO uses an external plan.
* `accounting.py` checks each entrant against its own scheduled departure
  and the number inserted at each step. A negative departure means the
  car has not entered. With undeparted records turned on, all due cars
  outside must be accounted for. SUMO can list a future departure too.
  A finish by teleport is included in finished, even when SUMO updates
  its summary one step later. Missing or invalid trip times give INCONCLUSIVE.
* `runfiles.py` reads positions by attribute name. Gridlock and stuck cars
  need a look every ten seconds through the last such time in the summary.
  Declare a late start with `--device.fcd.begin`. A ten-second recording
  starting at 303 has looks at 303, 313 and so on. Each look must contain
  the number running in the summary. Missing counts or unexplained gaps
  give INCONCLUSIVE, including when positions supply crossing times.
  Overlaps also checks coverage at the recording interval and needs
  `--collision.check-junctions true --collision.action warn`. Its middle
  depth is the median, averaging the two central depths for an even count.
* `gridlock.py` keeps **two clocks**. `seconds` measures the same cars
  blocking the same successors. `longest` is the greatest such age seen.
  `place_seconds` measures a continuous jam. ASSUMED matching rule for
  consecutive looks at the same place allows one car out and one in.
  Retained cars must stay on their lanes within 2 m of their original
  positions. A replacement inherits the same lane and 2 m test as the
  car it replaces. Exchanging cars with another circle, an ambiguous
  match or a break resets that clock. **Either
  clock reaching 300 s in a ring still present at the final look means FAIL.**
  For example, a fresh replacement can give 0 s and 300 s respectively.
  A recording spanning only 290 s cannot clear a 300 s fault.
* `service.py` counts each known route crossing between consecutive
  observations, including a short road that fell between them. A split
  turn still waiting inside has yet to pass. Only a departure from an
  observed waiting lane with a prior queue can earn queued credit. It
  goes into the new observation's second. Moving on by more
  than 2 m or reaching another stop line ends a wait; creeping does not
  (ASSUMED, the same 2 m as in `stuck.py`). A car that changes lane inside
  a junction is still making the same turn. Missing light letters stay unknown.
  ASSUMED interpretation of a five-minute window requires all 300
  one-second samples. The 150 queued seconds rule stays the same.
  The floor is the required minimum service in those windows.
* Use distinct recorded seeds with the same observation times. Control
  folders can be reordered with their route files. Each seed must match
  in both versions, including the IDs, scheduled times and roads of
  trips with turns. A parked car on a single road has no turn demand.
  Demand may vary between seeds. Conflicting seeds in the recordings
  or recorded cars missing from the schedule prevent a comparison.
  A due car without a planned or recorded
  path makes turn demand unknown. The comparison then gives INCONCLUSIVE.
* `choke.py` includes the last step. Seconds 0 through 299 at a one-second
  step fill the window ending just before second 300. Positions used
  instead of exit times need the matching net to identify which roads
  were left on the way into an internal lane (a lane inside a junction).
  Entry windows start when the simulation starts. The schedule and
  actual departures cover entries even before a late position recording.
  Only trips due during the run count toward each direction's share.
  Unknown turns of cars waiting outside are reported by start road.
  A mismatch with the summary waiting count also prevents a pass.

## Limits (read before trusting a PASS)
- A PASS means "these checks found nothing", not "the junction is right". Nothing here was compared with a street.
- Overlaps are judged from recorded positions, on a flat map: a bridge over a road would look like an overlap.
  Cars are rectangles; see "What time steps can miss".
- Rings: a car waiting to change lane beside a car in another lane is not linked to it. Every car counts as 5 m
  long (ASSUMED). A broken-down car is treated like a queued one.
- Blocked turns: the rule and its numbers are a PROVISIONAL draft. It needs three seeds and teleporting off.
  No turn has been confirmed legal on the street. A turn that never builds a queue comes out INCONCLUSIVE,
  so a busy junction with free right turns will rarely get a plain PASS. A very long green counts as one green,
  which makes the floor very low.
- Made for one junction or a corridor, not the whole city (the position file would be huge).

## Cost
Measured on a busy shared machine. On two jammed runs (600 m around a junction, one hour, 1 s steps, about
1.8 million car positions) all checks together take 20-25 s; the stuck check is about 5 s of that. The position
file is read once and kept in memory for the other checks if it is under 80 MB packed (about 0.7 GB of memory
for a 38 MB file). The locked corridor run (219 MB file, not kept) takes about 1.5 minutes before the stuck check.

## Tests
    python3 -m pytest -q tests
They build tiny road networks and run SUMO. Some older tests also need local sockets for TraCI.

## Comparison rules written before testing

ASSUMED fixtures and expectations for SOFTWARE TESTS only. No street or exam evidence.

* For a queue through 5 m and 15 m roads, expect the old check to miss some
  causes. Require the same original locked groups, queue counts and moving
  fronts before and after. Require a downstream red, give-way, full exit or
  circle to be identified when visible. Keep an empty or ambiguous path unknown.
* For each synthetic fault and its control, use the same trips at seeds 42,
  43 and 44. Require FAIL for the intended reason and PASS on the paired
  check in every seed. Expect the junction ring to trip gridlock, the left
  turn, merge and short road to trip stuck, and crossing priority greens to
  trip signals. A short recording or missing evidence cannot pass.
* Expect the actuated light warning at map load, even without trips.
  Compare identical traffic at a tiny light with and without a controlling
  detector. Expect green in both, with less extension when detection is
  missing. Require agreement with SUMO's warning and recorded green seconds
  on all three seeds before claiming this effect.

## Running the micro suites

From the repository root, use one worker on a shared computer.

    EXTRA_PYTHON_LIBS=/opt/pylib python3 city/micro/run_tests.py -j 1
    python3 city/micro/run_tests.py --jobs 1 --changed HEAD
    python3 city/micro/run_tests.py -j 1 --quick

ASSUMED runner choices. The default is two folders at once. Each gets a new
Python process so files with the same name cannot replace one another.
A folder containing `test_*.py` or `*_test.py` is a suite. A folder called
`tests` also counts if empty. In changed mode a surviving folder whose
last test file was deleted also counts as empty. Each file runs only in its own folder.
The table counts pytest cases from its XML report. A collection error,
empty folder or failed process also counts as failure. Details follow the
table. Quick mode stops each folder at its first failure and prints shorter
tracebacks. It still visits every selected folder.

`--changed REV` compares the working tree to a local Git commit, including
untracked files. It follows Python imports through other folders, even
ones without tests. A nested helper selects its enclosing suite when
one of the helper's imports changes. A change at the micro root selects everything. A
clean selection exits successfully. Looking at import statements cannot
discover every file opened by name, computed import or command run by
another program. Ambiguous module names can select extra suites. Run the
full command before accepting changes.

VERIFIED dependencies from the suite READMEs and tests include SUMO 1.29,
TraCI (a local connection to SUMO), Python packages, Node with Playwright
(a browser controller), Chromium and ffmpeg (video software). The workflow
installs these tools. No city build is required. The existing optional
working map test needs `WORKING_V2_BUILD`.

## Following a full exit

ASSUMED rule in `stuck.py`. After the verdict is fixed, an unexplained
front within 7.5 m of the end of its lane gets a second look. A car
needs its length plus 2.5 m. An empty piece shorter than that cannot
store it clear of both junctions. Follow the recorded route through such
pieces to a standing car whose rear leaves too little space. Follow that
car's own queue and route until its front or a circle. Stop at a choice
of lanes, moving traffic, room for another car or missing evidence.
The final explanation also checks the evidence for a red or give-way.
A missing lamp state or two possible links cannot establish which lamp
the car saw. The original decision still uses the same history.
The explanation is an inference from the final positions. A full exit can
be visible while the reason its last car stopped remains unknown.
The original groups, wait limits, alerts and queue sizes stay as counted.

Checked in review on two real locked corridor runs (half of the cars, seeds 44 and 42): verdicts, counts and times stayed the
same, but the five causes that said "unknown" there still say "unknown". So this helps on streets with very short pieces, not yet there.

## Actuated light warnings

    python3 detectors.py NET
    python3 detectors.py NET --log RUN/sumo.log

An actuated light can vary its green time. A detector senses vehicles.
A link is one permitted lane-to-lane movement. Its `linkIndex` is the
position of the lamp in the light's state string, counting from zero.
The first command asks SUMO to load the map with zero trips and stop at
second zero. The second reads a saved warning log. Use the matching net.
Both list the indices SUMO names in actuated link warnings and the lanes
they serve. A question mark means the index could not be matched. Phase-only
warnings do not identify links and are outside this list. A silent log
cannot establish that all detectors work. This report makes no edits and
does not affect PASS or FAIL.

VERIFIED SOFTWARE TEST from `tests/test_detectors.py`, SUMO 1.29, seeds
42, 43, 44. ASSUMED tiny junction, minimum 15 s, maximum 35 s. A west
lane serves a straight and a right turn. With their greens split, SUMO
warned for both links. With the two green together it did not. The first
straight green lasted the following numbers of seconds in seed order.

| Demand | Warned | No warning |
|---|---|---|
| Busy west lane alone | 15, 15, 15 | 35, 35, 29 |
| Also busy opposite lane sharing the phase | 35, 35, 35 | 35, 35, 35 |

The warned movement still receives green. In this program its own traffic
could not extend it. Traffic sensed on another lane in the same phase
could. The effect on any particular city green is unknown.

## False gridlock regression tests

    python3 -m pytest -q tests/test_false_gridlock.py tests/test_queued_service.py

ASSUMED small streets. A regression test repeats a known fault to catch
it coming back. Each pair keeps the same trips. Each original
fixture lasts 450 seconds with teleporting off. The tests run all checks. Each
named check must give FAIL for the planted fault and PASS for the control.
The original left and merge controls must still produce INCONCLUSIVE
for the through movement with no lasting queue. All other control checks
must pass. The additional cases below require an overall PASS.

| Planted fault | Control | Required check |
|---|---|---|
| Four cars held across one another's paths inside a junction | Release at 60 s | Gridlock finds the four-car ring |
| Left turn stays red with 11 straight cars behind | Ordinary cycle | Stuck names the left-turner and counts all 11 |
| One branch car gives way to a continuous line of cars | Branch has priority | Stuck names the branch car at a give-way |
| Both cars must exchange lanes in 4 m | Approach lanes lead to the intended exits | Stuck finds the lane-swap lock |
| Two crossing straight movements have priority green | Separate greens | Signals finds crossing straights |

ASSUMED merge fixture in `test_false_gridlock.py`. The stream uses
a platoon (a line of cars with regular spacing) entering at road speed
in both versions. The lock test still requires 360 s.

ASSUMED additional comparison. On each of the 30 recordings, compare
`check_stuck` with the code before this change. Expect exactly equal statuses, counts,
times and vehicle data after removing only group reasons and their printed
lines. Any other difference fails. No minimum number of changed reasons
is expected since these are different cases from the 5 m and 15 m street.

## Review rules written before rerunning the comparisons

ASSUMED expectations for SOFTWARE TESTS. Keep the original five pairs,
including their trip lists and the two inconclusive blocked-turn results.
Require each designated check to fail for the planted fault and pass on
the control for all three seeds. Expect no other control failures.
For the original controls require the exact overall PASS or INCONCLUSIVE
and the actual reason for each inconclusive turn.

For left and merge, also require **overall** FAIL and PASS on a second
pair with enough queue history to judge through service. Use the same
trips in each version, seeds 42, 43 and 44, all checks and unchanged rules.
Before the original event, add two rushes of straight cars at the light.
At the merge, add a temporary queue behind a scheduled loading stop
before the continuous stream. Expect both extra queues to clear before
the original event. Require all added vehicles to finish before that event
and retain the original fault and control assertions. The through service
check must actually count queued cars passing. The single left and branch
cars remain below its demand threshold. Check those cars individually.

For explanations require unchanged decisions and counts against the
code before this change. Expect to catch a false downstream red where
there is a choice of lanes, space or a moving car. Keep uncertain causes
unknown. For the runner expect a changed nested module to select its own
suite and indirect importers, and a missing last test to fail. For the
detector experiment keep the three-seed expectations above and check
the warning list independently against SUMO at map load.

ASSUMED extra history in `test_queued_service.py`. Before the original
450 s event, send 65 through cars at two-second intervals twice at the
light, starting at 0 and 630 s. Begin the original event at 1080 s.
At the merge, one car stops to load until 265 s and 12 follow it.
Begin the original event at 360 s. No original car is dropped. These
extra vehicles test how the blocked-turn check counts cars leaving a
queue. Its minimum count is called the floor. An ABOVE FLOOR result
for through traffic does not say whether the lone side car made it.
The tests check the individual trip arrival as well.
