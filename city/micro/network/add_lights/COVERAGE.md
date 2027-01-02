# Exact lane-path supplement, before its runs

ASSUMED SOFTWARE TEST setup; timings and demand-comparison rules do not change.
VERIFIED (stored movement tables): R16, R28, R40_2097040872 and R43 each have
some incoming-lane/exit-road pairs with more than one allowed exit lane.
The existing short_links probe requests only the incoming lane and road pair;
finishing such a route alone cannot prove which of those lane paths it used.

Pass rule: for every original movement, one isolated car must depart in the
specified incoming lane, choose the specified internal path and exit lane,
and arrive there without a lift, collision or >=300 s stop. Record departDelay
and timeLoss separately. Preserve every map byte and programme. Match the
same checks in none/rule/alternative; this supplements rather than replaces
the original whole-road isolation and one-second clock checks.

ASSUMED test-only configuration: 0.1 s steps, fixed requested arrival lane at
0.1 m onto the exit road, and autonomous lane changes disabled for that one
car. These settings select a lane path, not a traffic-flow repair. They never
enter a learned-demand run. Query the chosen next link while approaching and
verify its internal lane and exit lane, plus the actual trip departure and
arrival lanes. Expected result: each mapped passenger-car connection can be
selected and completed; this is a test expectation, not an observed fact.
Any missing, unselected or unfinished path prevents admission. Do not label
an unselected path a new fault if the baseline probe has the same problem.
The source scripts and fingerprints stay in this folder. All timings remain
ASSUMED; street location, timing and operation uncertainty is unchanged.
