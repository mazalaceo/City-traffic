# Small evidence files

`audit.csv` has all 52 REPORTED names, including the removed light. Coordinates
are MAPPED candidates; confidence and ASSUMED matching rules are separate.
Blank coordinates mean not found. `searches.json` retains alternatives and
search terms. `audit_inputs.json` fingerprints the read-only sources.
`controllers.csv` screens all main-road controllers; `unattributed.csv` contains
those without a MAPPED or REPORTED candidate. A nearby source is not proof of
build history. See `PROVENANCE.md` for the limits of that question.

`geometry.json` records the existing target turns, internal paths and request
tables (VERIFIED file data, MAPPED topology, ASSUMED generated paths).
The six `*_proof.json` files prove the strict text patch; their programmes are
ASSUMED. The seven `smoke_*.json` files record isolated SOFTWARE TESTS.

`runs/*.json` stores each completed SOFTWARE TEST immediately. Each includes
input and code fingerprints, source seed/options, scheduled-car counts,
delay bounds, local and nearby lift events, distinct long-stop cars and lane
locations, and main-road through service by incoming edge. `max_wait_by_lane`
keeps only waits of at least 100 s to fit the evidence allowance; all >=300 s
cars, including recovered ones, are counted. Lift warnings add cars removed
just before a sampled waiting-time counter reaches 300. Collision lift formats
are counted too. Nearby means roads touching a junction centre within 450 m,
plus the internal paths at those centres; this can include a long boundary road.

Delay bounds describe delay **within the observation horizon**. Uncertain cars
get an upper bound equal to their whole scheduled-to-horizon time. Eventual
delay has no finite upper bound for unfinished or lifted cars. `crossing`
describes the fixed planned cohort, including cars that never reach the crossing.
`standing_internal` distinguishes waiting inside the target from upstream waits.
The probe's `collision_cars` covers the whole simulated network.
For a cut-out, the JSON key `city` means all scheduled cut-out visits. It is
not a whole-city measurement. Only runs with scope `city` use all 26,352
original cars in the supplied 30% sample.

`state.json` saves experiment seconds and an interrupted-run marker. An
interrupted simulation is charged its full 1190 s ceiling on restart.
`coverage.csv` and `comparisons.csv` are generated summaries; missing pairs
are explicit. An incomplete or failed baseline never grants comparison success.
`long_stop_locations.csv` locates lane endpoint midpoints in the generated map;
actual stop positions and street conditions remain UNKNOWN. `clock_checks.json`
measures actual cycles and phase lengths with no vehicles. The original failed
equal timing and its 14 cut-outs are preserved in `retired_equal/`.
Every simulation result is a SOFTWARE TEST. No simulation here has passed an exam.

`review_before.json` preserves the earlier isolated/clock/verification records;
`review_checks.json` records the first review rerun. Current smoke and clock
files are fresh checks after the budget repair. `state.json` also charges the
previously omitted original isolated checks (initial_smoke_s) and review time.
A safety_in_progress marker is charged at its deadline when that safety check
is resumed. The demand-run input/code fingerprints have not changed.
