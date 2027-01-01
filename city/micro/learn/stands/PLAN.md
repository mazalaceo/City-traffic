# Declared before comparison runs

ASSUMED pass rule: every tripinfo vehicle attribute (apart from output-device
names), every vehicle route and exit time, and every lift warning must agree
exactly between the unchanged normal executable, piped FCD and libsumo.
Test a synthetic tiny map, an extracted real place, and the entire supplied
D_s42 day_016 demand (26,352 vehicles, supplied 30% development morning).
Source seed and options come from its tripinfo header; retain output devices.
Source tripinfo and lift events must also agree on the city case.
No traffic options are changed to improve movement.

ASSUMED expectation: both methods preserve traffic. FCD precision 17 is
needed for threshold classification; its effect on recorded decimal values
will be tested separately from traffic. libsumo is expected to cost less
than serializing and parsing every car each second. No time/memory pass
limit is proposed beyond the project resource limits.

ASSUMED cross-check: both unique IDs and all stand intervals must match
an independent slow full-trace reader, and IDs must match compare/measures.py.
Include creep across at least five pieces, exact 0.1 speed, two distinct
stands, recovery, arrival, outside waiting, lifts and window end. First slow
sample has duration zero. A lift at t ends the preceding observed span at
t-1 and resets a reinserted car at t, even without a missing frame.

ASSUMED optional spread: the 15 supplied D_s42 runs are five learned days
with three seeds, not 15 independent mornings. Describe ranges, lifts and
delay without selecting a diagnostic limit or inferring real traffic.

ASSUMED output comparison detail, fixed before cut-out/city runs: use precision
17 for all three new methods and require exact numeric trip attributes.
The supplied source uses precision 2: require exact times (departure, arrival,
duration, outside delay, waiting and stops), exact routes/exit times and exact
lift events; compare other numeric attributes at its printed precision.
Device names are compared separately by retaining the same output devices.

VERIFIED source inspection: chance directories contain tripinfo and logs only,
and their headers enable only the tripinfo device. Spread replays must preserve
that choice (no route-output device or edge measurement added). Each must match
every source trip attribute and lift warning. Route/exit-time source checks are
possible only for the five retained learned-day runs; absent chance routes are
UNKNOWN and are not reconstructed. Stand counts are the only new measure.

ASSUMED spread expectation fixed before running the remaining 14 cases: traffic
must match each supplied source by the same per-car checks. Stand spread is
UNKNOWN; the first morning's zero does not settle it. Report pooled variation,
per-learned-day seed ranges and spread of the five day means separately.
Undefined CV/correlation stays null. All 15 are SOFTWARE TESTS; no diagnostic
limit or independent-morning inference is proposed.

ASSUMED learner-integration pass rule, declared before its extra city replay:
the selected API must also preserve the ordinary learner's edge/route/trip
output data at its original precision, not merely today's vehicle movement.
The pipe's required global precision 17 changes printed edge speeds, which
can alter tomorrow's learned choices. Keep it for standalone measurement;
select native libsumo for the learner, with no precision change. Expect its
trip and route data and every edge interval/attribute to equal the supplied
D_s42 day_016 source exactly (headers and termination/performance text excepted).
Use the same source seed/options, one thread, a 1190-second limit and memory
check. Failure means the API is not accepted. The measured pipe/native cost
comparison remains evidence; correctness of learner inputs takes precedence.

ASSUMED review pass rule, before review comparisons: rerun every pytest file
sequentially, including both live tiny counters and the learner-output check.
Expect unchanged counts and ordinary XML data. Independently recheck retained
historical tiny/cut-out/city output and all 15 retained spread manifests/source
checksums; do not modify old execution fingerprints to match revised code.
Expect the historical summaries to reproduce. Missing raw spread trip/route
files limit independent per-car rechecking and must be stated, not reconstructed.
Crash durability requires output-file fsync before marker publication and
parent-directory fsync after rename. Inject a failed sync: no completion marker
may appear. A real power interruption is not claimed to have been tested.
