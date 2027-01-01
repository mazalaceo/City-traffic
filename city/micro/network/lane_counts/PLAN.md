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
