# Rules written before comparisons

Status: ASSUMED engineering rules for this SOFTWARE TEST; no real traffic verdict.
Evidence list and both candidate rules must be saved before running simulations.

Only the four ways named in TASK.md may lose lanes. Source: REPORTED city statement,
29 August 2024, https://hpa.ub.gov.mn/8226.html (supplied in the brief, not fetched).
The statement says four total lanes and 14–16 m; neither mapped geometry nor a
better queue result authorizes any other correction. Short signal widenings remain
UNKNOWN. A separate sensitivity version retains four lanes on the last 60 m before
the southern end; the length is ASSUMED. Confirm whether that end has a mapped light.

Candidate admission requires: unchanged bytes outside an explicit local whitelist;
all original road-to-road movements preserved, none added; no speed, permissions or
light plan changes; all lane references valid; SUMO load without additional warnings;
right-of-way dimensions and light links valid; free-driving times reported and any
change explained. A failed gate blocks a candidate from comparison. Do not repair a
failure by relaxing a gate. Report both failed attempts and blockers.

Comparison: D_s42 and N_s42 day_016 learned visits, before and both admitted versions,
matched SUMO seeds 42016, 42017, 42018, 42019, 42020 (ASSUMED five-seed diagnostic,
not the owner's 20 independent mornings). Preserve every visit in the selected area,
including repeat entries. Use observed boundary entry times where available; report
visits without a recorded exit and unmappable visits. No random demand thinning.
Run from time 0 through the source morning end 5399, with unfinished and undeparted
trips written. Keep original driver settings. Disable teleport removal in all cases;
this is a diagnostic observation rule, not a repair. No impatience or jam options.

Pass rule: all scheduled visits accounted for, no collision, teleport, missing turn,
new warning or invalid link. Delay includes outside insertion wait and unfinished
and never-entered visits up to the horizon. Show scheduled/entered/finished counts,
unfinished shares, delay per scheduled visit and seed ranges separately by demand.
No flow improvement threshold selects a road correction. This does not meet the
owner's full-map, 20-independent-morning comparison rule and cannot admit a repair.

Expectation (ASSUMED): two lanes may reduce storage and increase insertion waits or
queues; fewer conflicting lanes may also reduce some delays. The 60 m version may
help storage near the south end. Direction and magnitude remain UNKNOWN. A cut-out
can reverse a city result because it removes downstream blocking and upstream queues.

Resource rules: one heavy command at a time, one thread, no city simulation, each
subprocess timeout at most 1200 s, check free -m before simulations and require at
least 4000 MB available. Save each completed run atomically; resume by input hashes.
Keep evidence under 2 MB and all own files under 400 MB. Never edit .git; runner commits.

Pre-run construction finding (VERIFIED evidence/two_attempt1_checks.json): merging
four protected straight lane links into two caused an unsafe-green warning. The
candidate is blocked until fixed structurally. Revised ASSUMED lane allocation:
on incoming 1428339667#1, lane 0 retains its right turn, lane 3 retains its left;
lanes 1 and 2 alone go straight into new avenue lanes 0 and 1. All road-to-road
movements and all incoming lanes still have an exit. No light phase changes.
This is a lane-connection design assumption requiring review, not street evidence.

Before replay: collision.action=warn keeps colliding cars observable instead of
removing them; collision.check-junctions=true adds checks inside crossings. These
are ASSUMED diagnostic settings shared by every case. Any collision fails the
software safety rule. No warning is suppressed. SUMO_HOME and PROJ_LIB point to
installed local resources; XML checks stay enabled. All 2,935 D and 2,615 N planned
visits have recorded boundary entry and exit times (VERIFIED visit ledgers), so
no fallback boundary-time assumption is needed in these particular inputs.

Final pre-run rule is strengthened after the recorded failure: external/internal
lane endpoints must meet within 0.1 m (ASSUMED rounding tolerance). No new replay
is allowed unless this and all earlier checks pass. Both current candidates FAIL.
The 30 runs already completed before this defect was found stay in the archive as
INVALID comparisons, not traffic evidence. No failed check is waived.
Boundary correction: the final N cut has 2,619 visits after four fringe-junction
splits; every selected route edge occurrence stays. Recorded upstream edge exit
is an ASSUMED proxy for cut entry, omitting boundary-junction travel. It is not a
measured street entry time. Both demands have zero fallback boundary times.

Post-run sceptical review (not a preregistered change): centre-line measurements,
directional turn-field filtering and provenance wording were repaired. The source-
based four-way correction scope stayed fixed. Selected-edge occurrence counts are
now checked against source routes, not merely inferred from a small unit example.
The promise to preserve every original vehicle option was not established by the
extractor; only the fields listed in README are retained. Neither candidate passes.
The fresh guarded --end 0 loads have no warnings; geometry still fails. No new
traffic replay is permitted and no favourable delay can override these failures.

Round 2, before fresh replay: the city quote is confirmed by the requester after
opening the dated page. VERIFIED (requester verification), 29 August 2024; present
street condition remains UNKNOWN. Version A is now explicitly authorized ASSUMED:
approach lane 0 right, lane 3 left, lanes 1/2 straight. Alternatives: allow all four
straight lanes to merge into two under green (unsafe protected merge); reduce the
approach itself (no road source); change green/yield rules (different signal design,
not authorized here). No choice is selected using delay results.

Old internal paths replace converter geometry. Join old chain pieces, interpolate
old vertices with shared-tangent cubic Hermite segments, then move endpoints with
arc-position smoothstep displacement. This is C1 internally: no derivative kink;
export samples use at most 0.5 m of old arc parameter; physical spacing may vary. Reject self intersections. New waiting
splits use equal arc fractions and waiting junction coordinates follow them.
Length = sampled polyline arc length. Speed = min(old chain minimum speed,
new length / old chain free time); identical speed on the chain. Thus speed never
increases and ideal old chain time never decreases. The new flare split has no old
crossing path: it is a straight fan between kept ends, speed 16.67 m/s (model road
speed). All external speeds remain unchanged. Compare every represented ordered
link pair: restore old response/foes submatrices where converter regrouping differs;
list those differences, with converter regrouping as reason. No priority difference
between represented retained links may remain. Geometry end gate remains 0.1 m.
Old runs remain INVALID and must not be overwritten. Only after current gates and
whole-map byte proofs pass, replay the same five seeds and unchanged learned visits.
Expectation remains the earlier one; no favourable-result admission criterion.

Round 3 BEFORE runs (ASSUMED engineering rules, not calibrated from outcomes):
New receiving-lane merge: lower road class yields; equal class without signs:
yield to the stream approaching from the right. Never-simultaneous green streams
need no added yielding. Compare signed approach headings using their final lane
segments; no new street, lane count or signal program is inferred. Preserve all
other yielding pairs and declare only the two merge-pair exceptions.
First localize the previous collisions by receiving edge/junction and planned
stream pair. “Nearly all” means >=95% of each candidate's collision events at the
two declared merges. If it fails, investigate before trying the rule in traffic.
Tiny tests: same arrival time, both vehicle insertion orders, losing stream must
wait, winner must leave first, no collision; explicit request/foes and lane state.
Gate: no collision at either merge; each candidate's five-seed total per demand
must be <= the largest SINGLE baseline run from ten additional seeds per demand
(42021–42030). This conservative interpretation is fixed before seeing results.
Original five seeds and both demands unchanged. More delay is not a failure.
Approach queues: per-step SUMO halting counts, summarize mean and maximum by lane;
stuck: each vehicle counted once after 300 continuous seconds at speed <=0.1 m/s.
All limits above are ASSUMED diagnostics. Previous history remains INVALID.

Before round-3 comparisons: localization shows 33/132 two events and 32/122 flare
at the middle crossing, not the merges. Route predecessors identify the opposing
straight stream and the northbound left turn. Investigation found the round-2
artificial equal-arc waiting split at (32684.40953,32338.35791), about 8.2 m from
the old wait point (32690.63,32333.07). It lay inside the opposing path. Restore
old-chain split parameters before endpoint displacement; do not change its yield
rule. This is a repair of our path-copy error, not traffic fitting.
Tiny tests use solo controls to synchronize unimpeded arrival at the merge, and
reverse insertion identifiers. Waiting means delay versus that unimpeded control,
not a requirement that a yielding driver come to a complete stop. Initial FCD
stopping-time test counted insertion rest and was invalid; solo controls replace
that measurement. All eight paired proofs pass with 3 s losing-stream delay,
zero winning-stream delay and no collision. Offline FCD avoids unavailable TraCI
socket allocation. No network/install is used.

Round 4 FINAL attempt, before any vehicle run: compare every interacting ordered
link pair in every changed junction (not just recorded collisions). Model car is
ASSUMED length 5 m, width 1.8 m, matching normal SUMO passenger defaults. Clearance
uses the last 5 m of the waiting car's centre path, including its incoming road,
against the other path's 0.9 m swept half-width, plus own 0.9 m half-width.
Geometry tolerance 0.1 m is retained. Meeting is centre-line intersection; where
only swept bodies meet, use closest centre-line points and label proximity.
Keep the round-3 path curves, priorities, internal speeds and all driver settings.
General rule: for every yielding pair preserve at least the old front-to-meeting
arc distance AND make the whole waiting car clear the other swept path by 0.1 m.
Move the existing internal wait upstream only; never edit road ends. Combine all
constraints on one waiting link by taking the earliest safe position. If there is
no feasible position inside the crossing, reject rather than change priority or
road ends. Missing internal waits cannot silently be invented in this final pass.
Write pre-repair and worse-pair tables before tiny tests. No result-driven tuning.
After repaired-pair tiny tests and unchanged old gates pass, run only new candidate
cases for seeds 42016–42020 and 45016–45020, D/N. Reuse saved original before
records and add only missing before seeds 45016–45020. Use unchanged round-3 limits
D=2,N=5 per five-seed group, zero collision anywhere in either joining crossing.
Expected: safer waiting may increase queues/delay; neither is a rejection criterion.
Static-audit measurement refinement BEFORE any round-4 vehicle trial: use a rigid
5 m x 1.8 m rectangle aligned to the backward tangent at the waiting front bumper,
not the swept last-5m centre-path envelope. “Free width” is the remaining signed
separation from that body to the other car's 0.9m swept half-width. Negative means
body overlap. Tables also report the reverse response and possible common green;
response bits describe the model relation, not a claim about actual street signs.

Complete-redraw method, declared BEFORE runs (new method, one attempt).
Control redraw keeps every old lane count. Expand the junction set until every
leaving road has an existing centre-shape point at least 30 m arc distance from
both ends. Keep complete traffic-light controller groups. Split at the eligible
point nearest the road midpoint. Outer portions keep their original lane shapes;
only the inner area is redrawn from plain nodes/edges/connections/lights. Never
redraw the city. Reinsert all interior road lanes and complete junction blocks;
prove all outside blocks copied byte-for-byte. No copied old internal paths.
First gates: exact old movements and yielding, light programmes/link mapping,
0.1 m endpoint continuity, warning-free load, per-link free travel times within
2 percent. List every difference. If control fails a structural gate, stop before
vehicle runs: no admissible fair comparison exists. Otherwise run control versus
old, D/N, seeds 42016-42020 and 45016-45020, preserving all planned visits and
settings. Reuse only records with identical map, routes and options. Any joining
junction collision or blockage rejects control. Delay rising is expected possible.
Only then construct two/flare with identical converter settings, approach A and
the two declared yield rules expressed as converter priorities, never patched
request bits. Verify the resulting relation. Compare every clearance pair with
redraw: no unexplained regression; only lane-count consequences can be explained.
Candidate collision gate per five-seed group: zero at both complete joining
junctions, total <= largest observed old/control single-run count. Delay/queues
and stuck counts report spread; do not fit to results. Memory below 4000 MB means
wait and resume, not rejection. One simulation/process, one thread, 1200 s limit.
All results are SOFTWARE TESTS. Passing both drawings means delivering both
PROVISIONAL files, never choosing a lane arrangement without street evidence.

Boundary clarification BEFORE vehicle runs: also require the projected cut point
to be at least 30 m along every stored lane from each lane end; centre-shape
distance alone can include space inside a crossing. Interrupted static analysis
was not a traffic run; only the rebuilt, stricter-boundary control is evaluated.

Round 6, final small-area attempt, BEFORE construction or vehicle runs.
AREA gate: the three round-2 principal crossings plus every crossing on the
lane-changing corridor between them or in the same joined crossing. Count all
ordinary SUMO nodes (priority/traffic_light), excluding internal waiting nodes.
Maximum 15. Do not expand through shared controllers. If the required set exceeds
15, STOP with node IDs and reasons; do not remove mapped side-road connections,
merge real junctions, or silently exempt small entries to meet the cap.
Only if AREA passes: interpolate boundary centre-line midpoints >=8 m from ends;
for roads <16 m use their outer endpoint and retain the outside stop line.
Keep old lane widths/side placement; blend only last 5 m inside a cut linearly
if >0.1 m discrepancy remains. Outside the cut remains byte-identical.
Control old lane counts first: exact movements and yielding, <=0.1 m lane ends,
load with no new warnings, unchanged controller text/outer link numbers or proven
inner mapping, and free-time difference <=max(2 percent,0.3 s). Give converter
priorities explicitly where needed; restore retained request bits only if those
options cannot encode the old yielding, and document why. Byte proof required.
Then D/N, seeds 42016-42020 and 45016-45020, no collision in either complete
joining crossing, total <=largest original/control observed single-run count.
Only an admitted control permits two/flare, with approach A, declared merge rules,
all-pair clearance versus control and the same gates/settings. More delay is not
rejection. Both pass means deliver both PROVISIONAL maps, choose neither.
One simulation at a time; memory below 4000 MB means wait. Unit tests perform no
simulation or global process checks and must work alongside other users' runs.
Expectation: smaller cuts remove the round-5 expansion cause, but the area cap
may itself conflict with the mapped corridor's side-road junctions. Unknown stays
UNKNOWN. If AREA fails, no conclusions about redraw geometry or traffic follow.

Approved continuation: exactly the 21 round6_area nodes replace the 15-node work
limit. No other gates change. Up to three additional nodes are authorized only
if a cut is impossible, with reasons. Interpolate centre-line midpoint; roads
shorter than 16 m use the outer endpoint without moving the outer stop line.
Preserve lane widths, spread/side placement, stored custom external lengths and
external/internal speeds as converter input. Blend only the inner 5 m to fixed
outer lane endpoints if needed. Debug attribute/import mistakes before rejection.
Try converter connection pass/priority encoding before falling back to restoring
old request bits for retained paths. Preserve controller text and outside indices.
Free-time gate <=max(2%,0.3 s). Static gates and byte proof before serial D/N
control runs for both seed groups; candidates only after admitted control.
Expectation: the smaller area fixes expansion, not necessarily converter geometry.
Stop only on demonstrated remaining converter geometry/representation differences.
Tiny probes retain the earlier deterministic probe type (sigma=0, speedFactor=1)
only for paired-versus-solo synchronization, never as a comparison demand change.
The first tiny implementation omitted this existing probe declaration and showed
insertion-order speed-factor changes; that diagnostic is invalid as a priority
measurement. Restore the existing probe type and require near-zero winner delay.
Tiny fixture correction: use the earlier fixture's last-metre insertion at rest,
not a 30 m run-up that permits choosing another incoming lane. Calibrate solo
arrivals at their actual departure times. This changes no comparison-run driver,
speed, gap, trip or priority; it constrains the two probes to the tested streams.
Queue instrumentation: the first 40 reference/control runs have collision and
trip outputs but no per-second lane traces. Keep them valid. Add an unchanged
instrumented replay to measure approach queues and continuous 300 s stuck cars;
verify collision/delay equality with saved records. No parameter is chosen from
these repeats. Then measure two/flare identically. FCD traces are deleted after
each finished run's summary is saved; resumable records include input/code hashes.
