# Kept evidence

All results are VERIFIED SOFTWARE TESTS; no simulation has passed an exam.
MAPPED means OpenStreetMap topology. ASSUMED means a modelling choice.
REPORTED light names/date references come from ../reported_lights as described
in the parent README; present street operation and all timing remain UNKNOWN.

The four compressed maps are small, unchanged local drawings with open ends.
They are source fixtures, not proposed repairs, and let tests run without the
external data library. cuts.json records their source content hash and size.
places.csv lists every named-street node within 250 m of each landmark, lanes,
road classes and reasons. Graph neighbour counts are not physical street arms;
MAPPED outward road bearings and ASSUMED 25-degree arm groups are both kept.
landmarks.json fingerprints the input landmark source. sites.json retains all
plausible alternatives, place certainty and the nearest controller's nominal
programme. R28/R40 remain unresolved, regardless of simulation outcome.

Each *_patch.json stores only the signal change, its ASSUMED programme and
VERIFIED byte proof. *_gates.json contains zero-trip loads, measured clocks
and one isolated car on each movement, including separate entrance/road delay.
The shared R40 clock has a separate no-connector/disjoint-path proof.
city_proofs.json proves independent signal edits on both complete base maps;
these zero-trip compositions of alternatives are not admitted traffic maps.
base_equivalence.json checks whether any base drawing edit reaches a cut-out.

runs.csv.gz records every completed local run with waiting to enter
(departDelay) and delay on the road (timeLoss) separately, never-entered and
unfinished counts, long stops, lifts and safety counts. queues.csv.gz gives
approach queues. comparisons.csv.gz includes missing matched comparisons.
faults.json.gz retains every new stream-pair finding and zero-discharge
movement. Admission never uses the delay sign. Unknown collision context
withholds admission and is INCONCLUSIVE, not a claimed fault.

Complete raw compact run records, fingerprints and resumable schedules are
in ../work/, not in the kept evidence allowance. The final verification checks
them against current inputs/code and checks every scheduled visit and sample.
Retired setup/recorder runs stay in ../work/retired_recorder and do not enter
comparisons. development_failures.json records their correction.
The manifest and verification hash the kept tables. The v25y manifest labels
any admitted light PROVISIONAL and "timing UNKNOWN". A no-light handover adds
nothing to its base. Full demand, a street exam and real timings are not tested.

exact_paths.json adds verified exit-lane coverage for all 496 single-car
executions. exposure.csv.gz reports scheduled crossing visits by site/family;
zero exposure is a null result. boundaries.csv.gz lists retained entrance
lengths and boundary_unknowns.json retains missing arrival times. Lifted-road
delay bounds in the kept tables use bounds.py, not the raw pre-lift bound.
