# Small retained evidence

VERIFIED calculations from the named input fingerprints, under the ASSUMED
definitions in ../PLAN.md. All simulation results are SOFTWARE TESTS. No
simulation here has passed an exam; physical street conditions stay UNKNOWN.

morning_sSEED_DAY.json is an atomic checkpoint for a matched N/D route day.
It records source fingerprints, route summaries, twenty jointly ranked busy
main junctions, three SUMO seed repeats, outcome groups, lift locations,
source edge waiting and first-edge residence. Each run contains all 26,352
scheduled cars, including unfinished and never-entered cars.

Group labels overlap. Their outcome shares describe associated cars; they
are not mutually exclusive causes. N>D groups compare the SAME car's route
exposure, and use that common car membership for both arms. Counts at a node
are distinct planned cars per full route, not measured hourly crossings.
External-lane waiting/lifts are associated with the downstream node as a
proxy. Internal lanes identify their junction. No exact lift point is inferred.

waiting_s is cumulative SUMO trip waitingTime. Edge waiting is a separate
SUMO edgeData aggregate, summed without forcing equality with trip waiting.
It provides location information only for the original day seed. No per-step
source trajectories exist here to count continuous five-minute stops.
First-edge residence includes travel and may include junction traversal;
it is not an exact queue duration. Full trip delay bounds include insertion
waiting and censored cars, as explained in ../README.md.
insertion_s sums nonnegative recorded departDelay, including never-entered
waiting when SUMO records it. delay_lower_s/delay_upper_s always include
never-entered waiting; never_entered counts those car-run instances.

runs.csv gives the sixty supplied source run totals. source_coverage.json
records map-tag and building-field coverage, without inventing entrances or
restriction evidence. mixtures/ records each completed fixed-route simulation
immediately; large working outputs are deleted only after its record is saved.
Those records include commands using portable DATA and SUMO_BIN path labels,
all settings, available memory, fingerprints, timings and paired controls.
Raw temporary outputs can be regenerated and checked by their fingerprints;
SUMO header timestamps mean full XML bytes can change on rerun even when all
observed metrics match.

checks.json records the original 20-pass/1-fail pytest result and review rerun.
review/pytest.txt contains the complete review output. The failure is
strict experimental coverage, not suppressed or treated as a pass. See
mixtures/budget.json and coverage.json for the stopped computing plan.
review/audit.json independently reconciles source logs/routes, summary totals
and completed resource records. It does not reparse tripinfo or validate
physical traffic. review/summary.txt records byte-identical regeneration
of thirteen derived artifacts. Historical code archives explain old hashes.
