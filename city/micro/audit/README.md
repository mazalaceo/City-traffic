# Independent measurement audit

## Rules recorded before comparison

ASSUMED synthetic examples, plus consistency checks of published junction tables. Every simulated result here is a SOFTWARE TEST.
No street claims or exam. Compare the unmodified code with a hand count, equation
or decision written in each test. Pass requires equality (floating point within
pytest.approx tolerance), with the stated rounding only at display. A gate needs
positive evidence, complete coverage and matched inputs to pass. An explicit refusal,
inconclusive result or information-only status avoids a false pass. Test the decision itself
even when a different check might also fail.

| Area | Expected answer and risks to try |
|---|---|
| Checks | Each due car belongs to one end state. Count a teleport finish once. Count every known crossing, including internal lanes and skipped pieces. A partial interval cannot supply a full wait or green. Missing evidence and duplicate or unmatched seeds may slip through. |
| Learning | Sum elapsed seconds for everyone due, including waiting outside, then divide by all due. Expect exact slice boundaries to go to the next slice. Check zero exits, final slice, switches and stop rule. |
| Junction load | Compare tiny independent, shared and conflicting movements with hours of lane time by hand. Check busiest window edges, roundabout units, trip union and excess. Expect ordinary arithmetic to agree. |
| Working map | A comparison needs identical nonempty trips, times, seed and settings. Count cars once even after two lifts. Expect gaps in identity checks, missing evidence and threshold rounding. |
| Observation | Count only visible, eligible queued departures in the correct green. Check first and last cycles, boundary events, intervening roads, disturbance, units and uncertainty. Expect ambiguous partial cycles and sampling losses. |

## How to read the audit

VERIFIED against the named sources at revision `6c2b3e7`. [Findings](FINDINGS.md)
gives each failing example, affected figures, direction and possible repair. All
proposed changes and interpretations of ambiguous labels are ASSUMED. The published
numbers quoted there are VERIFIED as printed in the named files only. Whether any
published run actually had the triggering input is unknown unless explicitly shown.
No map or traffic claims were tested.

Run from the repository root, with the system Python and Node on PATH.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1
python3 -B -m pytest -p no:cacheprovider -q city/micro/audit
```

VERIFIED from `findings.py` and `conftest.py`. A fixture supplies repeatable input.
A stub stands in for a file reader, router, driver interface or external process
when only the calculation after it is at issue. An **xfail** marks an expected failure.
The helper compares the output with the hand answer and with the original
wrong value. Only that known discrepancy raises `Reproduced`. Unexpected
results, assertion failures in fixture checks and other exceptions still fail.
After a repair an unexpected pass also fails, so the reviewer can check it and
remove the mark. Add `-rx` to see reasons or `--runxfail --tb=short` to expose
the differences. Temporary audit runs and the Numba compilation cache stay outside the sources.
Use the normal Python search path. These tests do not need the optional map libraries.

### Reading the technical terms

VERIFIED terminology from the cited code. A **floor** is a minimum service
level. **Spillback** is a downstream queue reaching the road behind it.
**INFO** gives information without a pass or fail decision.
A **logit** choice gives each route a probability based on its cost.
**Headway** is the time gap between crossings. **Q** counts cars standing at
green and **L** marks the last of those seen crossing. A **median** divides
sorted values in half. A **range** here estimates uncertainty by recomputing
with different sets of cycles. A **linear program** picks the best allocation
that respects a set of linear limits. The **core** is a group of roads where
a car can reach every other road and return. A **warm start** imports earlier
travel-time estimates. **Convergence** means the stopping rule was met.
A **control** is the reference run. **TraCI** is the local connection some
tests use to control SUMO while it runs.

## What the numbers mean

VERIFIED by source inspection of the named modules below and the listed tests.
All thresholds, physical approximations, invented inputs and translations from
simulation to street concepts are ASSUMED. A seed fixes the random draw. An arm
is one side of a comparison. A slice or window is a block of time. A half-open
window includes its start and excludes its end. An edge is one directed road
piece. An internal lane connects two pieces inside a junction. A turn can have
several lane connections. A teleport lifts a vehicle from the road. One vehicle
can be lifted several times. A gate is a decision on whether a check passed.
Times are seconds, lengths metres, speeds metres per second unless specified.

### Checks

| Source in checks | Claim and calculation | Where to be careful |
|---|---|---|
| runfiles.py, netfile.py | Read planned departure by ID, final driven route, positions by timestamp and light letters by link index. Sample whole multiples of 1 or 10 seconds. Follow internal lanes and read conflict bits from the right. | Duplicate IDs overwrite. Offset sampling can omit frames. A missing link index leaves conflicts unknown. |
| accounting.py | For each summary time count departures from begin through that instant. Compare with cumulative inserted plus waiting plus discarded. Inserted equals running plus ended. Removed equals ended minus arrived. Cross-check arrival times and unique IDs against trip records including unfinished. Teleport total comes from summary, reasons from log, teleport finishes from trip records. | A final delayed arrival, a future ID or extra records for undeparted cars can break the interpretation. Never add the teleport count to the population. |
| signals.py, run_checks.py | Count findings by severity and kind per program, phase and link or pair. Check lengths, common destination lane, conflicts, priority, permission at least once and every next phase including wrap. Errors fail. Warnings, information and alerts alone do not. Overall failure precedes inconclusive, then pass. Elapsed time is wall time. | One light can give many findings. Unchecked geometry and absent programs can leave a pass. Explicit phase jumps affect yellow checks. |
| overlaps.py | Each type gives length and width. Project bumper-based rectangles on four axes, use least penetration above 0.05. Per unordered pair retain first time and lane of first ID, maximum depth, clip if lane change near first time (3 s) or heading evidence. Report depths, pair totals by kind and place, SUMO-only pairs and types. Interpolated-only pairs are separate. | One persistent pair counts once. Two encounters can have different causes. A bridge, an unknown vehicle size or a between-step jump can mislead. |
| gridlock.py | Every 10 s connect each stopped car (below 0.1) to a blocker on its path or short exit. Find groups where all members can follow those arrows back to each other. Report longest age and final groups, members, junctions, type and minimum age of retained members at least 300 s old. | Assumes 5 m vehicles and 7.5 m needed. Changing groups, gaps and several feasible lanes can change the answer. |
| stuck.py | Maximum of 300 s and three times the longest selected program cycle (default cycle 120). Sample every 10 s, reset anchor after over 2 m or change of road. Trace standing leaders and lane swaps. Count final heads, followers outside each head, slowly moving fronts, ended waits, first start, duration, position, green seconds and runs of green. Most frequent non-red reason wins. | Longest queue is peak stopped cars across **all** lanes of one ordinary edge including local starters. It need not be one line or the number waiting behind the reported head. A late start may hide road entry. |
| service.py | Demand is the smallest per-run number of scheduled cars using the turn at least once. Through counts departures from the waiting lane or first part of a split turn. In each 300 s window count seconds with a car below 2 m/s, prior-queue crossings, allowed lane-seconds and distinct lane greens. Keep windows with at least 150 queued seconds, even with partial recording. | Sampling can miss intermediate turns. The crossing goes into its new second, even when the queue was in the old window. More lanes give more chances. |
| service.py judge, check_service | Floor is half the greens or allowed seconds / 80, also try / 160 and / 40. Require demand 10, three runs, floor at least 3 each. Compare pooled one-sided 95% upper count with summed floors when all below. At least two qualifying windows per seed with zero total permission and zero cars have a separate loss rule. Jam, teleports and exit blockage can prevent judgement. | Exit share divides blocked by standing permitted head observations, including internal waits. More than half blocked can prompt inspection of simultaneous greens. Alerts use maximum wait at least 300 or pooled through down over 10% from at least 30 control passes. Seeds and exposures matter. |
| choke.py | Group turns sharing lanes. Count insertions and light approach exits, waiting beyond 15 s outside or over free time on at least 100 m where possible. Use whole cycles covering at least 300 s. Need two waiting per lane each second and one per direction carrying at least 25%. Count waiting and judged places, peak waiting, and losses relative to best earlier consecutive pair averaging at least 20. | Lose 30% for alert, 50% for 900 s for serious loss. First qualifying stretch gives start, length, mean later flow, loss and subsequent recovery. Pre-queue comparison is informational. Missing exits or an incomplete window can hide a whole stretch. |
| choke.py follow, find_choke, report | Follow the direction with most waiting car-seconds, through roads held over half the seconds (short storage reduces the required count). Report path, first free road, bottleneck windows, competing passes and total merge flow, lost flow, spillback, unclear or no way out. | A fork can hide a second cause. A bottleneck's worst stretch may be at a different time. |
| shortlanes.py | Among connections with car-usable endpoints excluding U-turns minimize sum of lane-index differences across up to five short pieces below 15 m. Report movements, unique pieces, changes per metre, nonrepeated worst locations, overlapping movements and midpoint of first piece. | A longer chain, closed intermediate lane or curved piece can defeat this screen. These are candidates only. |

VERIFIED null results in `test_checks.py`. One next-junction observation credited
the preceding service turn. Explicit equal exit times preserved three exits.
Four crossings exceeded 300/80 with three matched seeds. Six greens yielded a
floor of three and a full exit gave share one. Missing light state raised a
refusal. Continuous waiting at 20,20,10,10,10 failed the stretch rule. Losing the
last second reduced it to alert. Two stationary cars gave one follower and two
on the road. Repeated overlap gave one pair at 1 m. The last-to-first light jump,
never-green error, minimum one lane change, duplicate trip failure, missing log
and aggregate status priority behaved as expected. A road with one inbound
and one local starter had two stopped cars and one crossing. The next summary
updated a delayed teleport finish to one finished and zero driving. With 301
samples the choke check accepted the first 300-second window.

### Learning

| Source in learn | Claim and calculation | Where to be careful |
|---|---|---|
| simulate.py, learning.py run_day | Scheduled is driver count. Entered has nonnegative depart. Finished additionally needs arrival and no removal flag. Split others into entered unfinished and never entered. Total trip minutes average delay plus duration over everyone / 60. Wait uses everyone, drive only entrants. Flag a lower bound if any unfinished. Count teleport log events. | Depends on undeparted delay being elapsed and every ID occurring once. An ended removal can be grouped with unfinished drivers. Multiple lifts count as multiple events. |
| simulate.py read_edge_times, roadgraph.py | Length / mean speed floored at 0.1, including unfinished samples. Default to free time if unobserved. If no exit or arrival and accumulated waiting exceeds one slice, charge at least a slice plus next time, working backwards. Sum internal times along each connection and average its lane chains. | Partial intervals still use the configured full duration. Car-seconds can exceed one interval without continuous blockage. Missing samples look free. |
| learning.py, paths.py | Blend old and observed times by weight. Advance a clock by edge and connection, clamping outside the slice table. Plain is elapsed time. Felt adds repeatable taste on edges and turn penalties. Best search keeps one cost per road. For an entered unfinished trip add estimated remaining route cost to duration for choice only. | A partly driven road may be charged again. Timing across a sharp speed change or an internal chain is approximate. |
| learning.py quality | Fixed sample up to 3000. Gap and gap today divide summed positive savings by current costs under beliefs and today's table. Without taste, penalties remain. Share above both saving limits, their cost share and median saving use that sample. Turnback share uses opposite roads within 1000 m. Estimate/experienced is median plain estimate / positive completed drive, else absent. | Outliers, different samples, penalties and missing finishes affect interpretation. A zero median when nobody qualifies is a placeholder. |
| learning.py choose, run, run.py | Day seed is base × 1000 + day or fixed base. Reconsider share is probability bounded by minimum and one, first share / day. Switched divides changed overnight paths by all drivers. Count new paths, stored paths per driver and on-road changes separately. Threshold uses both limits, logit draws with exponentially declining weights. | Stop compares rounded saving share with threshold over consecutive days and minimum day. Log displays day, means, gap, shares, unfinished sum, lifts and wall seconds for simulation and whole day. Report takes last days and min/max, even for unlike runs. |
| reroute.py | Draw rounded eligible count once. At each look compare remaining felt costs using current speeds for two slices. Record successful vehicle, time, road, old and new paths, saving and change number. | Whole current road used even midway. Near junction, decision starts on next road. Distance already driven matters. |

VERIFIED in `test_learn.py`. The two-second SOFTWARE TEST gave trip 0.033,
outside wait 0.022 and entrant drive 0.033 minutes. No saving, no switch and
no completed ratio. Exact slice edges, blocked 30 + 4 s, two lift events,
fixed 3 of 10 eligible, delayed completion and final rerouted path agreed.
Using the same SUMO command with a summary file, the checks accounting
test passed with entrant records alone. Adding undeparted records exposed
a mismatch in the checks reader. A separate stub supplied one completion, one unfinished entrant and one car
still outside. Trip, entrant drive and outside means were 82/180, 55/120
and 27/180 minutes respectively, to three decimals.

### Junction load

| Source in network/junction_load | Claim and calculation | Where to be careful |
|---|---|---|
| study.py passes, flows_at, build_junction | Accumulate static road seconds after departure, one row per adjacent pair. Count per hour, optionally filter peak or first/last pairs or scale by 60 / departure minutes. Use drawn turns, foe indices and approach headings. Skip opposing left conflicts. Merge constrained by outgoing lanes. Require two conflicting main approaches for headline. | Loops create visits. Missing connections can lose demand. Peak selection and dropping local rows can remove a conflict entirely. |
| capacity.py, study.py junction_result | A phase is a set of compatible movements. A linear program allocates time and cars subject to approach and exit widths, optionally drawn incoming lanes. Minimize required hours, separately maximize served in usable hour. Ratio is hours / usable share. Excess is wanted minus maximum served. Multi-phase lost share is phase count × 4 / 120 when enabled. | Fewest covering phases may differ from phases the optimum actually uses. Large covers use a greedy estimate. Saturation variants change junctions, ring formula stays separate. |
| study.py roundabout_results | Entry demand counts outside-to-ring visits. Circulation counts ring-to-ring at that node. Capacity is lanes × 3600 / follow × exp(−circulation × (gap − follow/2) / 3600). Generous divides circulation by ring lanes. Update served fractions halfway toward the new estimate until the maximum change before damping is below 0.0001 or 60 iterations are reached. | Report maximum demand/capacity and sum positive deficits. Re-entry and unfinished iteration can distort throttling. Two main entries suffice even without proven conflict. |
| study.py summary, main | Count pieces and 80 m groups by assigning each to the first nearby group in descending excess order. Rebuild above 1, 1.2 and 1.5 with tolerance 0.000000001. Report nonmain overloads, sum deficits overall, per kind and worst per group. Trip share uses union of crossings of overloaded nodes and ring entries over all routes. | It counts a trip once, even if delayed at several places. Peak and local variants still use all trips for this exposure statistic. Scenarios include drawn lanes, time loss, circulation, detours, demand spreading, sharing and extra lanes. |
| study.py main outputs | CSV gives key, rank/group, type, coordinates, street names, rounded flow, deficit, detour deficit, scenario ratios and highest incoming static volume/capacity. Top 30 keeps one piece per group. Ring JSON lists rounded entry terms, generous circulation and both capacities. | Ring location uses first node, grouping uses centroid. Ratios displayed as 1.00 can exceed one. Strict circulation need not equal displayed generous circulation. |
| study.py main facts | Trip count, overloaded ordinary nodes with all approaches within static limits, count of roads above static capacity, correlation of all edge occurrences with static volumes, mean on-road seconds, roads above 1900 per lane, largest light approach occurrence count per lane, distinct endpoint roads and top floor(5% of them) endpoint share. | Static arrays and units must align by ID. Road occurrence includes trip endings. Very small sets may give zero top roads or undefined correlation. |

VERIFIED in `test_junction.py`. Independent streams required 0.75 h, crossing
or shared-exit streams 1.5 h. A shared drawn lane left 200 unserved. Gap units,
arrival accumulation, local filtering, scaling, strict threshold, trip union
and single worst deficit agreed. Stored generous CSV and summary agree on
435 pieces, 345 groups and eight positive top-place deficits within rounding.
Two arrivals exactly an hour apart gave one in the busiest hour.

### Working map

| Source in network/working_v2 | Claim and calculation | Where to be careful |
|---|---|---|
| loadtest.py sample, run, main | Seeded sample without replacement of rounded share × recognized vehicles. Report requested share, seed, end and teleport settings, integer vehicle statistics, parsed lift events, distinct lifted IDs, reasons, collision warning lines and optional stuck check. | Requested share can differ from realized share. Input formatting and log vocabulary matter. Recording also changes collision options. |
| loadtest.py worst_places | Assign normal lane to downstream node, internal lane to its junction. Greedily group within 60 m of the largest seed node. Rank top 20 by events, report place count, anchor coordinates and streets, reason counts, guess from modal reason, light, road under 15 m or change within 30 m. | Unlocated lifts disappear here. Modal lane and anchor can differ. Guess is ASSUMED. |
| control.py | Extract IDs, read frozen departure and endpoints, optionally translate last piece. Count router output vehicles, running vehicles and log events. Gate compares new with 1.25 × control and prints integer limit. Alternate map mode only reports. | Missing routes and unmatched settings can still compare. README describes cars at 30% demand. |
| gates.py parts, connected, traps, dead_ends | Build passenger road graph. Largest mutually reachable group by piece count supplies length share and rounded km. Count pieces in same undirected group outside core, km and main subset. Dead ends have no forward passenger exit, except within 300 m of border. Compare old names after stripping split suffix. | Largest by count may differ from largest by length. Entirely separate groups are outside the trap count. |
| gates.py lost_turns, missing_turns | Compare mapped benchmark links directly or across at most 60 m of new pieces. Count normal lost, accepted exceptions and gone U-turns separately. Missing junctions count unconnected approach/exit pairs grouped by node, excluding near reversals and mapped bans. Report main-road subset and samples. | Missing translations, alternate paths, classification of U-turns and rule coverage matter. |
| gates.py short_by_cause, split_named, forced_before | Count main pieces below 15 m by old short location or old endpoint count. Below 5 m separate main, other and named exceptions near rounded midpoint. Compare forced movements by first short road endpoints within 15 m and similar incoming and outgoing directions. CSV lists new movements and metres. | Close parallel roads and chains differing after the first piece may match. Several exceptions can share one named location. |
| gates.py all_gates | Count signal errors and display refused repairs. Check unsupported and confirmed missing lights. Read no-route count, changed zone pairs, sum outside-zone ends, require more distinct starting pieces and count small-street full-speed starts. Count PASS, FAIL and INFO rows. | Most totals are supplied by the build report. Missing audit alone gives INFO. Only FAIL controls exit. A clean individual row can coexist with a failed build. |

VERIFIED in `test_working.py`. Seed 7 propagated. At control four, five passed
and six failed. Split endpoint mapping preserved departure. Internal junction
with underscore, wrong-lane reason parsing, a collision warning, rounded length share,
one trapped piece and no main dead ends on residential roads agreed. An
absent light audit gave INFO and an explicit missing count of one gave FAIL.

### Observation

| Source in observe/measure | Claim and calculation | Where to be careful |
|---|---|---|
| tap.html | Counts stored taps, green and car events. Millisecond video times, clock offset and day wrap, playback speed, frame step from selected frame rate. Queue attaches to preceding green within 0.05 s forward tolerance, rounded and clipped to 0–20 for lanes 1–5. | Raw counts include disturbed and partial cycles. Manual edits, same file name and size or wrong frame rate can mislead. |
| from_sim.py | Select lane if any link always agrees with main light. Timestamp transitions one step before label, other movement green after red as crossing green. Queue at green includes slower than 5 km/h on lane or exclusive feeders, capped at 20. | Another approach can be parallel. Sparse frames, mixed arrows and time cuts can misclassify light or queue. |
| from_sim.py crossings | Interpolate to front wheels 1 m past line, otherwise optional first sight inside. Length over 7 m is big. Last standing ID to cross in same lane before next green gets L. Count exported cars, green starts and excluded lanes. | Short roads, repeated visits, missing positions and a changing lane affect membership. |
| measure.py cycles_of | Green to next green. Reject disturbed or bad yellow/red order. Last green can supply partial measurements. Durations by subtraction including green plus yellow and cross green minus red. Associate queue with closest green within 10 s. Keep lane between first and last observed car cycles. | Reported cycles used includes partial greens. Per-value counts differ. A final invalid green can be silently discarded. |
| measure.py measure, report | Per lane, all complete cycle counts, mean waiting, big and missing-L counts, yellow/red totals and means. Queue ends at L, including intervening arrivals. Time gaps after fourth through L on green, excluding both sides of big cars. Pool gaps for mean, median, count, holes over 4 s. | Fourth time needs four small cars and absent Q or Q at least four. Lost time subtracts four times the pooled mean gap in cycles with eligible fourths from mean fourth time. This can differ from the separately reported gap pool. Pooling across lanes weights by available observations. |
| measure.py number, how_much.py | Report contributing cycles, value, min/max, 95% range after five cycles. For means, omit one cycle at a time and scale variation by a t multiplier that widens intervals for small samples. Median resamples cycles with replacement and widened tails. Clamp count lower limit to zero. | Repeated cycles need independence. Below five text gives spread only. Median below ten is flagged. |
| how_much.py study | Simulated video minutes rounded up from 140 s cycles. Target steady gap 2 s or 2 + 0.03 × 5. Lost target first four gaps summed minus four steady gaps. Compare median full widths / 2 and share of retained trials covering targets for old resampling and new ranges. | Long gaps cut by yellow can censor the target. This is a method experiment with ASSUMED distributions. |

VERIFIED in `test_observe.py`. A disturbed middle cycle was dropped, first
and last boundaries split correctly in raw taps, two eligible gaps gave mean
and median 3.5 s and one hole. No L gave no gap or lost time. At exactly
5 km/h a car was excluded from standing. The wheel crossing was at 0.5 s.
A five-value mean interval matched hand arithmetic, and the synthetic cycle
length and pooled gap and lost-time equations agreed.

### Additional coverage rule recorded before comparison

ASSUMED pass rule for empty evidence. A summary showing running vehicles
requires a corresponding position sample. Expect the gridlock and stuck
checks to accept regularly spaced but empty frames. Expect the choke check
to miss sustained outside waits for trips lacking route edges. Each check
should refuse to clear that condition when evidence is missing.

## Self-review comparison plan

ASSUMED before rerunning. Expect the original 94 audit cases to reproduce
29 passes and 65 assertion failures. Require every old case to run again.
For each changed test, require a hand answer, a specific observed mismatch
and a separate failure on any unexpected intermediate result or exception.
Keep debatable interpretations as explicit tests and label them separately.
Expect an inbound car and a local starter to count as two stopped, one inbound.
Expect different elapsed times in the mixed trip test to give an equally weighted
all-driver mean. Expect a full-window clock check to catch the final sample
loss, a rounded stop decision to differ close to its limit, and the matched
seed control to agree. Stored totals must reconcile at displayed precision.
Pass the audit harness only with no unexpected failures, skips or unexpected
passes, and reproduce the same failures when marks are disabled.

ASSUMED additional self-review cases. With ten crossings in every run, comparing
three runs to four must either reject the comparison or use matched seeds.
Expect an erroneous pooled 30 versus 40 loss alert. One car at 0 and one at
3600 seconds cannot occupy the same half-open hour. Expect the time-edge
control to count one. With a 5% stop limit, 50 of 1001 is below the limit
even though four-decimal display gives 0.0500. Expect the stop to be delayed.

ASSUMED supporting check. Run each reviewed folder's own pytest suite
unchanged, one suite at a time. Expect the existing assertions to pass.
Report any environment-dependent skip separately. These SOFTWARE TESTS
cannot validate the audit's expected answers or actual street conditions.

ASSUMED final cross-checks. Repeat the three-car run with summary output.
With undeparted records enabled, accounting should match one entrant and two
waiting without calling all three entrants. Expect a false accounting failure.
Without those records expect PASS. Five queued crossings with a big vehicle
fourth should yield no eligible steady gap. Expect the explanation to deny
the five crossings. An absent light audit should give INFO, but expect a
nonempty audit missing its actual count to give a spurious PASS. For a
crossing at second 300 check both raw through and queued credit. Expect one
through, zero credited if only the preceding window qualifies. This last
case checks the boundary convention without prescribing which second to use.
