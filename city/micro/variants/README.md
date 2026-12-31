# Junction variants

What came out so far, in plain words: [RESULTS.md](RESULTS.md).

## Rules written before comparison

ASSUMED. SOFTWARE TEST only. No street claim or exam pass. Compare all listed cases on the
same scheduled cars and driver settings, seeds 42, 43 and 44. Reject unrelated net edits or
unsafe lights before simulation. Require all shared checks to pass for a clean comparison,
no missing routes, removals or teleports. Keep failures and inconclusive results visible.
A range describes the software output even on a faulty run. Missing data, lost accounting
or unroutable demand prevent a verdict. Never select a rule by its performance.

ASSUMED. For each measurement compare the smallest and largest value across the three seeds
of each case. SENSITIVE if any two ranges are strictly apart. ROBUST for the same result
on all runs, including a unanimous yes or no for locks. Otherwise CANNOT TELL. Overlap
alone cannot prove agreement. Report the span across case means and the full span too.

ASSUMED expectations before running

- At a small crossroads the protected turn should have its own green. A ban can leave some
  trips with no path. Light and lane changes need not have a measurable effect at low loads.
- At place 1 expect more left turns with a separate arrow than with give-way green, none
  directly with a ban and different travel times. Expect overlaps on the frozen geometry.
  Keep both the target and its southern neighbour for the detour. Cut demand once at the
  outer ends of their roads. Keep the resulting local origins and destinations fixed.
- On the corridor expect the merge counts to depend on priority at half load, less clearly
  at quarter load. Locks may vary by seed. Use the pilot's fixed shares. In both examples
  estimate time to reach the boundary at the road speed limit, without queues or junction
  delays. Use all resulting departures through at least second 5400 and one-second steps.

## Run from the repository root

VERIFIED (engine.py, examples.py). Use a new output directory each time. Set BENCH to the
read-only benchmark directory. The small command below uses the cut made by the first one.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
V=city/micro/variants
python3 "$V/examples.py" place "$BENCH" runs/place
python3 "$V/engine.py" --net runs/place/cut.xml --routes runs/place/trips.xml \
  --junction cluster_6582117909_8838466512_8838466513 --variants "$V/place.json" \
  --end 5400 --routing-net "$BENCH/net.xml.gz" --out runs/another-study
python3 "$V/examples.py" corridor "$BENCH" runs/corridor
python3 -m pytest -p no:cacheprovider -q "$V"
```

Use small nets for simulation. The optional routing net is searched only, never simulated.
Each run uses one thread with teleporting off and a 20-minute time limit.
Read `study/report.md` and `study/table.csv` for place 1, or the same files in each
percentage directory for the corridor. The generic command writes them directly in its
output folder. Re-read saved files with `python3 "$V/summary.py" runs/place/study`.

## Make a list of alternatives

VERIFIED (plans.py, journeys.py). See cross.json for a crossroads, place.json for left turns,
merges.json for a merge. Each entry starts from the same input. Give it a unique `name`
using letters, digits, underscores and dashes. An edge is a road in one direction.
A movement connects one incoming lane to one outgoing lane. Lane zero is on the right.

| kind | What to supply and what changes |
|---|---|
| base | Keep the input exactly. The tool runs an unchanged case first when present, even if listed last. This gives the blocked-turn check a reference. |
| permissive | `turn` is [incoming edge, outgoing edge]. The left turn gets give-way green (g) with an opposing straight movement that has priority (G). If ambiguous give the zero-based `phase` number. |
| protected | Same turn and optional phase, plus `seconds` of exclusive green. Take the arrow and its yellow out of the shared green. Preserve nominal cycle length. |
| prohibited | Remove the turn including all its lanes inside the junction, its signal positions and its rows and columns in SUMO's conflict table. Assign a new route only to cars needing it. |
| lanes | `from` is the arm. `links` gives its **complete** list of [incoming lane number, outgoing edge, outgoing lane number]. Keep every road pair and the lane counts. |
| merge | `yield` names the incoming edge that gives way, or `zipper` true makes arms take turns. Use on a priority junction. |
| timing | Supply `greens` in seconds in phase order, `cycle` in seconds including yellows and `all_red` of 0 or 2 seconds after each yellow. Uses fixed timing. |

VERIFIED (plans.py). A phase is a part of a light cycle with one set of colours. The tool
expects a single sequential program for a signal edit, with separate link numbers for the
target. Timing needs alternating green and yellow stages. An all-red must allow every green
to end on yellow. The arrow needs room in the shared green and inherits its yellow duration.
With a traffic-responsive light, its maximum green is shortened too, its minimum is kept
and the actual cycle can vary. No extra lanes. SUMO's netconvert calculates the rules for
a merge or changed lane use. Only the local pieces are put back. Lane changes require an
identical drawing for every surviving path. Unsupported changes stop before simulation.

VERIFIED (journeys.py). Use sorted, explicitly scheduled vehicle routes (inline or named, edges only) or
plain edge-to-edge trips, optionally with vType driver definitions. No flows, stops, intermediate
waypoints or route distributions. Use whole seconds for exact step alignment. Set the end later
than every departure. Trips are routed once on the base graph before comparison. The graph
is the list of roads and their legal next roads. ASSUMED routing uses SUMO's sumolib
fastest path by empty-road time for that vehicle class. An existing route stays fixed unless
it contains the ban. If a path goes outside the simulation net, enlarge the common cut.
If no path exists, the original vehicle goes in no-route.xml. Its time stays unknown.
The scheduled file is checked against cars.xml plus no-route.xml, including vehicle attributes
and type definitions. Unaffected paths and the relative order of drivers must match too.
The table's entered, driving, finished and outside counts come from the shared accounting
check for the routable cars. Add the no-route count to get back to the full schedule.

VERIFIED (engine.py, journeys.py and summary.py). A speed factor is the multiplier SUMO
draws for a driver's desired speed. When a ban leaves some drivers without a route,
SUMO first loads the full schedule on the input net. It saves the drivers at second zero
before any car enters. The reduced set of routable cars gets those exact factors in
each seed's drivers.xml. This keeps later drivers from taking the omitted drivers' draws.
If nobody can travel, the table shows NO RUN with blank measurements. No-route cases
cannot pass overall, even if the checks on the cars that could travel passed.

## How to read the files

VERIFIED (engine.py, summary.py). The net contains its active light plan. lights.xml repeats it
for inspection. net.diff gives the exact changes against base.xml after formatting both files
alike. Changes in signal string length can affect every movement in changes.json even when the
only addition is a period of red for that movement. A seed fixes SUMO's random choices.
Each seed has its own SUMO outputs. checks.txt includes warnings and alerts. A FAIL or
INCONCLUSIVE stays in the table even if the three seeds give identical numbers.

ASSUMED measurements use the entire run. Counts use recorded exit times from the incoming
road with another road on the route. Repeated visits count again. The wait is all stopped
seconds recorded by SUMO plus the delay from scheduled to actual entry, including time
outside up to the end. Mean trip time uses every routable trip from scheduled departure.
For unfinished trips it is a lower bound, ending at the common stop time. A lock means
the shared stuck-car or ring check failed. If neither failed and one cannot decide,
the lock is unknown. A ring means a circle of stopped cars waiting for one another.
Three seeds describe a range. They give no statistical guarantee.

## Examples and limits

VERIFIED (examples.py and pilot/enebish). Place 1 keeps the benchmark's central junction,
the junction immediately south and all their incident roads. Other ends are boundaries.
A visit starts when the car reaches a retained road and ends when it leaves. Repeated visits
use separate numbered IDs. Boundary trips are fixed **before** the ban. Both ends are kept
even when an unrestricted city driver would have avoided the area. The route search for the
ban uses the entire benchmark with the connection removed in memory. A second search uses
the original city endpoints for every affected car. See original.xml, rerouted.xml and
no-route.xml beside cut.xml. That separate audit has no simulation or traffic times.

ASSUMED (place.json). The arrow lasts 10 s. This is a test of one possible split. The
benchmark's give-way plan is the unchanged case. No drawing repairs were applied.

ASSUMED (merges.json and pilot/enebish). Use the pilot's 4.2 drawing, base lights, route
repairs, driver types and nested samples. M1 retains the avenue giving way. M2 makes
356298475 give way instead. M3 uses SUMO's zipper at the whole junction, including its
third approach. These runs use one-second steps and speed-limit boundary times rounded to
seconds. The pilot's usual loaded travel times are unavailable. Its published run counts,
step size and measurement window differ. These results cannot reproduce that study.

### Crossing count clarification before re-reading the comparisons

VERIFIED (place 1 give-way seed 42, vehicle v21243.1 in vehroutes.xml and fcd.xml.gz).
SUMO records exit from an approach when a car enters the junction. At second 25 this car
was still inside and reached the next road at second 29. ASSUMED. To measure cars through,
exclude the last exit of any car still on an internal lane in the final position record.
Expect small downward changes to counts in unfinished runs. Keep the same pass rules.

VERIFIED (audit.py). From the same working directory, before moving the output tree, run
`python3 "$V/audit.py" --routing-net "$BENCH/net.xml.gz" runs/place/study runs/corridor/25 runs/corridor/50`.
For a study using a larger graph, the routing file must match its stored SHA-256 fingerprint
(a number calculated from the file). The audit rebuilds cases from base.xml and scheduled.xml.
It compares nets, light plans, differences, routes and missing cars byte for byte, checks
recorded file names, seeds, thread counts and end times, and repeats the accounting check.
The summary also checks actual vehicle IDs, types, speed factors and unfinished records
before calculating measurements. Only drivers who entered have trip records. The saved
files alone cannot show whether a file was changed during a run and restored afterwards.

## Independent review plan before rerunning

ASSUMED. Run all project tests in this folder again, including the synthetic SUMO tests.
Also repeat the command-line crossroads, place 1 and both corridor loads in fresh folders.
Use the original rule above for a clean comparison. Separately, expect all original tests to
pass and all per-seed measurements and check results to match the saved outputs. Require
the same nets, light plans, schedules, assigned paths, missing IDs and numeric results.
A repeated failure remains a failure. Check raw SUMO evidence before accepting a table.
Expect damaged or mismatched files to be rejected, including a changed path with the same
ends, a missing entered car or a false no-route claim. Expect an all-unroutable case to
state how many have no route and never imply the missing runs passed.

VERIFIED (original runs/cross, seed 42 tripinfo.xml). Dropping the unroutable car from
the SUMO input shifted the next driver's random speed factor from 1.07 to 0.95. ASSUMED.
For the corrected synthetic comparison expect only the ban's results to change. Require
each remaining driver to keep the full schedule's draw for the same seed. The ban must
still show one no route and the whole comparison must remain CANNOT TELL.

VERIFIED (engine.py, summary.py). Each recorded seed in checks.json now includes the queue
fronts and gridlock rings found by the shared checks. For an unfinished trip, the measurement
also handles a half-second simulation step by looking for the actual last sample at end minus
the recorded step. The generic examples above still use one second.
