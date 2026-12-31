# Reproductions and review notes

**Status: found, not yet repaired.** Each row has a small test that shows the difference. A repair turns that test into an ordinary passing one.
First check of a published decision: the new-map gate counts lift events, not cars; counted as cars both verdicts stay the same.

**CONFIRMED** means VERIFIED behavior of the named code on an ASSUMED case.
A PASS on incomplete evidence is judged against the audit rule in README.md.
That rule is ASSUMED where the original interface gives no such guarantee.
Individual gate results do not establish an overall build verdict. A single
cause can affect several tests. The separate interpretation section shows
where reasonable definitions give different hand answers.
Each test name below omits `test_`. Each row points to a strict pytest xfail.
Line numbers refer to `6c2b3e7`. The source folder for each section also holds
the README whose figures are discussed. A published value is VERIFIED only as
printed. All impact estimates and suggested repairs are ASSUMED, conditional
on the triggering input. Historical impact remains unknown. No production
measurement has been changed. All simulation results are SOFTWARE TESTS.

## CONFIRMED in checks

| Test in test_checks.py and source | Observed versus hand answer | Exposure, direction and suggested repair |
|---|---|---|
| waiting_records · accounting.py 78–84 (in test_learn.py) | One entrant and two outside in real SUMO output. Writing the two undeparted records turns PASS into FAIL with alleged totals of three entered and three driving. | False accounting failure. Check nonnegative departures against inserted and check waiting IDs separately. The normal checks/runfiles.py 204 options omit this output, learn/simulate.py 70–71 enables it. Learning means were correct here. |
| future_replaces_missing · accounting.py 52–54,80–84 | PASS when the only entrant is scheduled for 10 and the run ends at 1. A due ID disappeared. | False clean accounting even with correct aggregate totals. Match every trip to an eligible departure and verify actual entry and presence. |
| last_teleport · accounting.py 66–89 | At the documented one-step lag, finished 0, finished by teleport 1, driving 1 for one entered car already finished. | Final finished low and driving high by one per pending update. Reconcile the lag in displayed states too or show raw summary and a separate pending category. The subset must never be added twice. |
| position_order · runfiles.py 129–140 | Reordering attributes gives speed 90 and position 0 instead of 0 and 90. | Edited position files can bias queue, service, rings and wheel timing either way. Validate attribute names before reusing the order or parse the XML. Native fixed-order output was not implicated. |
| empty_results · run_checks.py 62–64 | Empty result list passes. | False aggregate pass for a library caller. Require at least one recognized result and complete expected checks. Normal command adds checks. |
| extra_run · run_checks.py 84–88 | Four requested simulations invoke three, yet the check stage receives four folders. | A stale fourth result can shift any total either way. Validate count before starting and require a seed for every folder. |
| missing_program · signals.py 52–56 | One controlled link and no light program gives PASS. | Signal and working-map error totals too low if a plan is missing or external. Inventory controllers, read supplied external plans or mark unresolved. |
| missing_collision_settings · overlaps.py 341–344 | Unconfigured empty collision list and one empty frame give PASS. | Missing evidence can hide SUMO-only pairs. Require recorded junction checking and reporting options and adequate frame coverage. |
| short_recording · gridlock.py 260 | 30 looks over 290 s accepted against 300 s. | False pass for a shortened recording. Check actual first and last times, continuity and coverage through run end. |
| changed_ring · gridlock.py 204–215 | Two pairs exchange partners at 300 s in a stubbed blocker trace. Both new rings reported 300 s old. Longest unchanged ring lasted 290 s. | Ring ages and final faults high. Track the same cycle of blocking relationships at consecutive looks. If a changing jam is desired, report it separately. |
| late_record · stuck.py 286–289 | Already on fourth road at first frame, no exit times. Entry printed as departure 0. | Entry too early, time on road too high, first-place ordering at risk. Use departure only on first road. Keep later unknown times unknown. |
| three_turns · service.py 165–181 | A single step across three connections yields 1,0,0 instead of 1,1,1. | Through and last pass too low, possible spurious jam or control alert. Walk uniquely known route transitions including internal links, reject gaps or lifts, keep queued service separate. |
| separate_stops · service.py 245–251 | Two isolated stopped samples separated by motion give 3 s continuous wait, at most 1 s per stop. | Maximum wait high and 300 s alerts easier to trigger. Reset on movement as well as departure from head. |
| seed_checks · service.py 67,301–306,345–347 | PASS for 7 repeated three times, for 1/2/3 against 4/5/6 and for three against one. | False confidence in service outcomes. Extra control runs inflate loss alerts and fewer suppress them. Pair distinct recorded seeds and verify demand and duration before comparison. Standalone service and comparison status could be separate. |
| equal_flow_alert · service.py 345–347 | Ten through in each run. Three against four runs gives an alert of 30 against 40 despite zero change per matched seed. | Apparent loss high with extra control runs, low in reverse. Compare totals over equal exposure and the same distinct seeds or refuse. The alert alone does not fail service. |
| unknown_demand · service.py 274–279,318–339 | Ten scheduled trips without edge lists and no driven routes yield PASS as undemanded. | Demand low and loss can disappear for never-inserted trips. Use known paths or flag unknown turns and refuse a clean decision. |
| last_window · choke.py 587–594 | Samples 0 through 299 treated as shorter than one 300 s window. | Last window and consecutive losses undercounted. Derive exclusive end from the last sample plus recorded step, confirming coverage. |
| skipped_road · choke.py 119–124 | From a directly to the junction after b gives one exit at 1 instead of two. | Upstream exit shifted or lost, waiting high, bottleneck attribution can move. Match internal junction to route progress or require recorded exit times when ambiguous. |
| invisible_ring · gridlock.py 233–263 | All 401 frames empty despite one running car in every summary. PASS. | False gridlock clearance. Verify vehicle coverage against each summary, allowing documented lift timing and rejecting unexplained absence. |
| invisible_queue · stuck.py 327–331,367–371 | The same inconsistent run gives PASS and no standing queue. | Head and queue counts can be too low. Reconcile sampled frames and summary before interpreting queue length. |
| outside_only · choke.py 278–281,598–616 | Two vehicles wait outside for 901 samples on a one-lane start. Unknown paths produce PASS with no lasting queues. | Waiting places too low and false pass. Preserve trip origins, reconcile insertion waits and mark unknown turn assignments inconclusive. |

The checks README's overlap example of 152 pairs, 151 clips, one other and
2.08 m deepest is exposed to missing positions or sources. The median issue
alone cannot change those figures. The working-map README's 33% and 12% head
shares depend on head detection. An incorrect entry label alone can affect
ordering, without changing the number of heads.

## CONFIRMED in learn

| Test in test_learn.py and source | Observed versus hand answer | Exposure, direction and suggested repair |
|---|---|---|
| best_at_boundary · paths.py 88–104 | Reach final road at 9 and spend 100 or at 10 and spend 1. Returned 109 instead of 11 s. | Best cost high, possible savings and gaps low, convergence too early. Retain alternatives arriving in different time slices when later arrival can finish earlier. Validate against enumeration on tiny maps. |
| penalty_minutes · learning.py 331–340, paths.py 47–57 | Paths of 11 and 10 s with a 30 s preference penalty on the former give gap 0.75610 instead of 0.09091. | Driving-time gap, savings and eligible share inflated here. Separate plain time comparisons from preference costs, including route search, or explicitly report both. |
| stop_rounding · learning.py 307–309,337 | With the prior streak set to two, 50 of 1001 drivers can save on day eight. Their share is below 5% but rounds to 0.0500. Converged is false. | A qualifying streak breaks and stopping is delayed. Compare counts or the full share before rounding. The listed repeated-day shares are above this boundary. |
| one_slot · learning.py 99–104,365–388 | One memory slot switches for a 1 s saving despite 10 s threshold. | Switched share high for this configuration. Compare before evicting the current route. Default five slots not demonstrated affected. |
| warm_clock · learning.py 177–179 | Halving slice width copies old second 1 into time 0.5. About 47.36 instead of 50 s. | Initial beliefs low here, either direction in general. Align by saved begin and slice times or reject incompatible clocks. |
| recent_street · reroute.py 35–40,109–125 | At 100 m along a 1200 m road the previous street is forgotten. The stub accepts a prohibited return, logged saving 190 s. | Allowed reroutes and apparent savings high. Use actual driven length of current road and distinguish a look ahead from completed travel. Only enabled rerouting is exposed. |
| all_classes · roadgraph.py 18–20 | Explicit allow-all excludes cars and disallow-all admits them. | Accessible edges, route counts and travel costs can move either way. Interpret SUMO class groups consistently with shortlanes.py and check connection permissions. |

The README's repeated-day can-save values 0.173, 0.138, 0.129 and 0.098
and corresponding gaps 0.126, 0.055, 0.057 and 0.025 are sensitive to
cost definitions and missed alternatives. The two effects can oppose one
another. Changed choices can move subsequent teleport ranges either way.
The direct two-second mean test found no missing waiting cars.

## CONFIRMED in network/junction_load

| Test in test_junction.py and source | Observed versus hand answer | Exposure, direction and suggested repair |
|---|---|---|
| busiest · study.py 109–112 | Seconds 1 and 3600 fit in [1,3601). Only one counted. Also fails for 2 and 3601 and for 301 and 3900. | Busiest volume low. Five-minute starts cannot capture both arrivals in these examples. Search from each sorted arrival, excluding its exact one-hour endpoint. The published two places and 1450 excess in the peak variant could change. Composition and ring effects make the net direction unknown. |
| missing_turn · study.py 133–134 | Five traversals of one turn absent from the map become zero without a flag. | Wanted volume low and a conflict can disappear under any scenario. Reconcile counted movements to input and fail or show unresolved volume separately. |
| same_places · study.py 250–276,383 | Three pieces spaced 60 m, central one has highest excess. One place above 1 becomes two above 1.2. | Stricter count high here. Define groups once and test any member against each threshold. Use stable IDs across scenarios. Stored results/summary.json lists 345 groups generous and 346 at 1500 per lane. Those variants change saturation only. |
| second_entry · study.py 185–205 | One trip enters twice. The last entry in node scan order overwrites the first. The first stream admits 1440 of 2000, half circulating at M. Reported 788.47 instead of 720 cars/h. | Circulation high, capacity low here. Direction can reverse with entry order. Attribute each circulating visit to its preceding entry in route order. Impacts ring JSON, ratios and excess, potentially the generous 2604 attributed to the largest ring. |

The README's generous 8/2/1 places, 37% exposure and 4549 excess are
sensitive to lost turns and repeat ring entries. The window issue applies
only to peak variants. Grouping affects place counts and place excess.
Trip exposure uses the union of overloaded pieces before grouping.
No recalculation of city flows was performed.

## CONFIRMED in network/working_v2

| Test in test_working.py and source | Observed versus hand answer | Exposure, direction and suggested repair |
|---|---|---|
| same_trips · control.py 86–96 | PASS with no cars, only one of two routed, or 40 s departure mismatch. | False comparison. Check nonempty unique IDs and departures across sample, frozen selection and routed output, plus actual simulation coverage. Reject mismatches before judging. |
| unknown_seed · control.py 88 | Missing seed silently compared as 42. | A historical default may be right but is unverified for this input. Require recorded seed or independently verified legacy metadata. Comparison can move either way. |
| same_settings · control.py 89 | A 600 s test compared with 7200 s or lifting off compared with 300 s. Both passed. | Control can accumulate more events, raising limit and making pass easier. Match end, teleport and collision settings or decline the comparison. |
| repeat_lift · control.py 94–96 | One ID lifted twice against one ID lifted once fails the documented cars rule. | Event ratio too high here, too low with repeats in control. Compare distinct IDs in both arms. Keep event totals as a separate diagnostic. |
| wanted_cars · control.py 30,39 | Attribute order with departure first turns one vehicle into an empty set. | Wanted and routed totals low. Parse XML by element and attribute name in both readers. |
| sample_format · loadtest.py 42–46 | One inline XML vehicle at share one yields zero. | Trips drawn and subsequent counts low. Parse vehicles independent of indentation, preserve referenced types and routes and verify output count. |
| place_cars · loadtest.py 127 | Two events for one ID reported as two cars at one place. | Local car count high and rankings at risk. Distinguish unique IDs and events for clustering, ranking and reasons. Summary already has both totals. |
| zero_warnings · loadtest.py 69–70 | Synthetic line “Collisions: 0” counts as one warning. | Warning count high if totals appear. Parse actual warning records separately from statistics and lift messages. Source log vocabulary in historical runs unknown. |
| bridge · gates.py 146–156 | Long path reaches shared piece after 55 m and cannot add 10 m. Valid 15 + 10 path then ignored. | Lost turns high, false fail. Keep shortest known distance and revisit on improvement up to 60 m. |
| unmapped_turn · gates.py 167–175,335 | With empty translation one lost benchmark turn gives empty lost list. | Lost count low, false pass. Require coverage of all benchmark endpoints and flag any missing translations separately. |
| fast_start · gates.py 305–307 | One residential max-speed trip with speed before origin gives zero. | Unsafe start count low. Read XML attributes independent of order and reject unknown origins. |
| share · gates.py 87,318 | 9799.9 / 10000 is 0.97999. Display rounding to 0.98 passes. | False connectivity pass. Compare unrounded lengths before formatting. |
| missing_lights · gates.py 365–366 | Absent lights report passes as zero unsupported lights. | False evidence pass. Require a measured field and mark absence inconclusive. |
| partial_audit · gates.py 367–369 | No audit gives INFO, one confirmed missing gives FAIL, but a nonempty audit with no count gives PASS. | Missing light count treated as zero, false pass for this gate. Require an explicit measured count or return INFO for unavailable evidence. |
| empty_trips · gates.py 370–380 | Empty trips and zero report yield four individual passes for routing, zone totals, geography and full-speed starts. | False individual passes. Require positive matched trip counts and complete endpoint and speed records. Distinct-start spread fails here, so the entire build need not pass. |

The working_v2 README gives control 213 and 337, limits 266 and 421, and map totals
294/379 and 1778/1586 at 30%. The printed limits equal the integer parts of 1.25 × 213 and 1.25 × 337.
Unique-ID counts and rerun outcomes are unknown. These cases do not establish
a reversal of either published decision. The forced-change 298 and named
scrap seven are different gates. No demonstrated correction to those totals.

## CONFIRMED in observe/measure

| Test in test_observe.py and source | Observed versus hand answer | Exposure, direction and suggested repair |
|---|---|---|
| big_fourth · measure.py 321–322 | Five queued cars crossed on green. The fourth was big so the only steady gap is excluded. Report says no green had five crossings. | Crossing count implied too low. Distinguish excluded gaps from a short queue. The empty gap sample itself is correct. |
| lost_uses_reported_headway · measure.py 275–285 | Fourth at 10 and eligible gaps 2 and 4. Second cycle has a big first car. Headway 3, lost 2 instead of 10 − 4 × 3 = −2 s. | Lost time high here, negative warning missed. Other gap orders reverse it. Compute fourth and gap pools independently on each resample or label the different headway used. |
| time_cut · from_sim.py 83–93 | For [1,5) returns green at 0 and misses green at 4. | First/last cycle, queue and lane means can shift either way. Convert light labels to event time first, then apply the same cut as cars. |
| short_exit · from_sim.py 111–114 | One crossing already on next internal lane or beyond a short exit returns zero. | Cars and eligible gaps can be low, gaps between remaining cars high. Resolve the route across multiple pieces and use elapsed distance for crossing time. Reject ambiguous gaps. |
| two_visits · from_sim.py 130–139 | One ID standing only on its first visit marked L twice. | Queue membership and gap count high in a later green. Mark a specific crossing event per lane and cycle. |
| missing_frame · from_sim.py 101–103,133–137 | Missing green snapshot gives measured Q = 0. | Waiting underestimated, eligible queues lost. Require evidence at green or mark Q and L unavailable. |
| clock_rollover · tap.html 127–131 | At 59.999 s displays 0:60.00 and exports clock 00:00:60.00. | Invalid clock at rounded boundary. Round whole time to hundredths before splitting minutes and seconds. Numeric time_s unaffected. |

These can affect future tap reports and simulated pilot comparisons. The
README's synthetic coverage table uses how_much.py directly with no big-car
flags or simulation export. No effect on its published percentages was
demonstrated. No street video or sealed material was used.

## CONFIRMED outputs with an ASSUMED definition

VERIFIED by the marked cases in test_checks.py and test_observe.py. The label
or sampling rule needs clarification before treating these as defects.

| Test and source | Observed versus hand answer | Exposure, direction and suggested repair |
|---|---|---|
| middle_depth · checks/overlaps.py 361 | Depths 0.5 and 1.5 print middle 1.50 instead of median 1.00 m. | Middle high for even counts under the median reading. Average the middle two or label upper middle. No change to deepest or pair count. |
| half_window · checks/service.py 53,112 | 150 queued samples alone create a floor of 1.875 instead of zero complete windows. | Floor and eligible count high under the five-minute rule, verdict either way. Track recorded exposure and exclude incomplete first and last windows, or publish an explicit partial-window rule. |
| final_totals · observe/measure/measure.py 182–183,295,351–352 | Last green has observed yellow and red crossings, one each. Prints totals zero. | Totals low under the literal crossing label. Retain observed totals separately from complete-cycle means or explicitly label totals as complete cycles only. |
| visible_queue · observe/measure/from_sim.py 133–137 | Q capped at 20 but L attached to 21st standing car. | Under the assumed visibility limit the timed queue is too long. Select the visible IDs in queue order before picking L, or label Q as clipped and disclose full visibility for L. |

VERIFIED control in test_local_starter. stuck.py 244–247 reports two stopped
on the road and service.py 165–181 reports one inbound crossing. Both are
correct for their respective populations. ASSUMED risk if the first figure
is read as a queue coming from one upstream junction. Count by route origin
and visit when that narrower measure is needed.

VERIFIED control in test_crossing_at_300. service.py 179–180 counts a
crossing at second 300 using the previous queue but the new window. One
through, zero credited to the qualifying window. ASSUMED risk of low service
if the intended clock is the queued interval ending at 300. State whether
the timestamp refers to the observation or the preceding interval.

## SUSPECTED only

VERIFIED source paths below, ASSUMED risks. No reproducer establishes a wrong
published result for these questions.

* **Checks.** choke.py 443–444 anchors entries at zero even when observation starts
  late. The historical queue definition and impact remain unknown.
* **Learning.** learning.py 288–290 may charge an entire partly driven edge in
  remaining time. simulate.py 94 and learning.py 297–301 group flagged removals with unfinished entrants. Check final SUMO
  removal semantics before interpreting that as cars physically still on road.
* **Junction load.** capacity.py 40–54 approximates large phase covers.
  study.py 202–216 can reach the iteration cap without a convergence report.
  Lines 298–299 check equal route counts without proving identical trip
  identities. Exposure of the detours comparison is unknown.
* **Working map.** loadtest.py 53–59 uses different collision settings with
  recording. Line 35 depends on warning wording and lane presence. gates.py
  207–209,266–275,288–291 can treat nearby distinct pieces as the same.
  Assess locations before changing the named exceptions or forced-change count.
* **Observation.** from_sim.py 71,80–94 accepts a shared-color link on a
  mixed lane and treats any other incoming green as cross green. Parallel
  movements can bias all-red. how_much.py 74–91 compares finite green samples
  with unrestricted gap targets. Censoring near yellow may alter coverage.
  The full repeated-video experiment was outside these hand cases.
