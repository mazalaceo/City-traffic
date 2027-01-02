# A training-only refit: design, no run

> **2 January 2027:** the existing driving times have unclear usage rights. Proposal to the board: do not use them as training observations until the supplier answers. See [the feasibility report](../../validation/FEASIBILITY.md), decision 3.

ASSUMED proposal for review. No observations, fit or exam were opened or run.
VERIFIED code references below describe the supplied implementation, not a
verified travel model. All future simulations remain SOFTWARE TESTS until
an independently reviewed examination establishes a stated level of validity.
Here a forward calculation means the model's prediction for chosen settings.
A crosswalk means a matching table between model movements and observation
records, not a pedestrian crossing. A regularization penalty discourages
unnecessary large parameter changes; lambda sets its strength. Validation
holds out part of the training set; an exam is separate untouched evidence.

## Freeze before fitting

ASSUMED freeze a versioned manifest containing the v25p network, accepted
evidence-based repairs, lane permissions, priorities, signals, speeds, vehicle
behaviour, departure-hour definition, building and place snapshots, zone
boundaries, endpoint screens and draw seeds. Freeze the 87,841-trip total,
the departure-time distribution, trip-purpose assumptions, and the endpoint
access model. The current 26,352-car cohort is a reduced SOFTWARE TEST; its
delays or counts cannot be multiplied by a constant to predict full traffic.
Never change the total, capacity, green time or removal policy to fit counts.
If a source repair changes the manifest, restart the fit under a new version.

VERIFIED (city/scripts/model.py): City.build_graph connects each zone to
eight main-road starts and finishes at an ASSUMED 20 km/h. City.prepare sets
road time and capacity; make_od sets relative zone demand; load assigns it;
solve balances route choices. The eight connectors must be replaced for a
building-end model. Altering weights while retaining those connectors fits
the wrong forward calculation. The supplied city/scripts contains model.py,
build_inputs.py, export_view.py and data utilities; no fitting entry point
or training objective is supplied. Do not invent its historical procedure.

ASSUMED implementation plan: change City.build_graph in model.py to accept a
frozen, explicit building-access graph, including usable local streets and
legal lane-turn connections, rather than eight zone-centre connectors. Make
load/solve consume that graph and map simulated edge or movement flows to
training observation locations through a frozen crosswalk. Give make_od
explicit normalized origin/destination shares and a fixed total. Keep the
old connector mode for the development reference. A new city/scripts fit
entry point would call these functions, save parameters/manifests and write
training and validation residuals separately. This lane changes NONE of
those files. build_inputs.py must not regenerate zones during optimization;
export_view.py would later read a separately labelled building-fit setting.

ASSUMED critical detail: pin each trip to its drawn directed street and
position BEFORE route search. Merely attaching every building to one zone
vertex lets the shortest-path search choose whichever building exit is
fastest; it destroys the building-end distribution. load needs explicit
weighted endpoint-pair queries, or equivalent aggregation of IDENTICAL
endpoint pairs, rather than one freely choosing source/sink per zone pair.
make_od supplies zone-pair totals; a frozen conditional draw distributes
them over actual access-point pairs. Partial first/last edges retain their
distance and cost. City.prepare also needs an explicit frozen local-road
cost model: its present CAPACITY table covers main classes only. Unknown
local capacities are a model-design uncertainty to resolve or preregister
as sensitivity cases, never an optimizer's way to improve the result.

## What can move and what stays fixed

ASSUMED first candidate has sixteen adjustable numbers: seven independent
log origin-sector contrasts, seven destination-sector contrasts, log distance
scale tau_min, and log radial origin scale rate_km. The eighth contrast on
each side is minus the sum of the others; the resulting geometric mean
multiplier is one. This removes duplicate ways to change the same shares.
Apply contrasts as changes to the frozen baseline sector weights, with zero
contrast meaning unchanged. Use settings entry 5, identified by the existing
demand README as the frozen draw's setting, before inspecting observations;
do not select another existing setting because its fit looks better.
Use contrast bounds [-log(2), log(2)] INCLUDING the derived eighth contrast;
use tau_min in [5, 120] minutes and rate_km in [1, 100] km. These are declared
sensitivity bounds, not measured confidence limits. If validation cannot
identify them, reduce the number of free contrasts, rather than widening
bounds after looking at an exam.

ASSUMED fixed: total trips, departure timing, zone definitions, all network
capacity and speed factors, signal seconds, congestion exponent/alpha,
the 75/25 forward/reverse mix, the 75/25 attraction/population mix, building
eligibility, floor defaults, attraction coefficients, access radius, parking
and gate handling, excluded same-zone pairs, the feasible pair support,
route-learning rules and convergence target. Existing
settings supply baseline numerical values; this design does not inspect
observations or assume those settings are physically correct. No free
parameter for individual junctions, buildings, lanes or individual zone pairs.
Changing building weights needs its own evidence and later preregistration.

ASSUMED preserve each trial total exactly. Normalize both sector-weighted
shares, balance the nonnegative zone-pair table with a fixed convergence
tolerance and reject unreachable demand. Normalize the resulting directional
mixture back to exactly 87,841 before drawing explicit trips. Keep the same
car IDs and departure multiset; use fixed draws per car across candidate
parameter sets. Unlike the diagnostic mixtures, this future refit may change
zone-pair shares, because those are what it is fitting. Endpoint positions
must remain in their assigned zones. An unreachable trip is a failed fit,
never a trip to drop. The final integer draw must have exactly the frozen
total; report rounding and zone-pair deviations from the continuous table.

## Exact objective and training validation

ASSUMED only records explicitly designated TRAINING may enter. Their count,
locations, periods, uncertainties and available measurement types are
UNKNOWN here. The owner supplies that manifest to the future fit; this work
neither searches for it nor recreates it. Exclude records with incompatible
time windows or definitions by rules written before fitting, and publish
coverage; never infer missing values from the simulation itself.

ASSUMED compare actual directed movement or screenline crossings in the
observed interval, not all cars whose eventual route contains a junction.
Sum simultaneous incoming approaches only if that matches the instrument.
The present static solver cannot produce actual timed crossings or queues.
Use it only to screen candidate route/demand settings. A final training
objective needs a frozen timed loading stage (for example the existing SUMO
pipeline) after static route initialization, with explicit endpoints and the
same learning protocol for every candidate. Its output supplies movement
crossings and travel times, averaged over a preregistered common seed pool.
This final fitting stage needs separate full-demand computing authorization;
it is designed here, not run. If only static fitting is affordable, label it
an approximate development fit and retain the unresolved timed-count error;
do not silently equate full-route intentions with observed hourly passages.
If training travel times exist, use the exact observed origin, destination,
departure interval and inclusion rules, with all scheduled model cars. If
only counts exist, do not add an invented speed or delay target. At each
location compute r = log((predicted + u)/(observed + u)), where u is 1 car
for counts and 1 second for travel times. Use Huber loss: r*r/2 if |r|<=1,
otherwise |r|-1/2. First average records within each location/day group,
then average groups within each measurement type; average the available
type means equally. Add lambda times the mean squared sector contrasts and
squared log ratios of tau_min/rate_km to their frozen baseline values.
The units, grouping, Huber cutoff and equal type weights are ASSUMED and
must be agreed before data access; do not choose them to rescue a fit.

ASSUMED use four grouped folds from TRAINING, keeping every observation of
one corridor/day block together. If the available independent groups cannot
support four folds, the design is blocked until a smaller split is declared
before fitting. Hold one fold for validation, fit on the other three, and
repeat. Choose lambda from {0.1, 1, 10} by mean validation loss, choosing the
largest within one standard error of the best. Refit once on all training
with that lambda. Use the same fixed route-draw seeds for all candidates and
separate preregistered seeds to test stability; publish every candidate's
training and held-out losses, boundary hits, residuals by region/time and
route convergence. A low training error with worse held-out groups, unstable
coefficients, large boundary hits, or unexplained regional errors signals
over-fitting or model inadequacy. Reduce flexibility or report failure;
never use an exam to select another lambda or endpoint rule.

ASSUMED an inner deterministic search (for example, bounded coordinate
search, fixed parameter order, halved steps until relative objective change
<1e-4 or a declared iteration cap) finds a candidate, not a global optimum.
Publish the stopping rule, all starts and unresolved convergence. Verify the
forward solver, observation crosswalk, route connectivity and total-demand
checks before the optimizer. Use the static calculation to screen candidates;
its results cannot certify individual queues or the building-access model.
Full-demand microscopic fitting/checking needs separate computing approval;
the present one-process, 30% and 20-minute limits still apply to this lane.

## The junction-load trap and the new exam

REPORTED (TASK.md and demand/FINDINGS.md): building ends can put up to about
50% more cars through particular main junctions at the SAME trip total.
VERIFIED (model.py): changing access changes route opportunities. Thus a fit
may need to redistribute origin/destination shares or expose a wrong road,
not lower trips or increase capacity. Never match a main-road count by
pretending local access vanished. Show movement, approach and time-specific
residuals so an aggregate city mean cannot hide these changes.

ASSUMED freeze the chosen fit, draw seeds, route-learning stopping rules,
observation crosswalk and acceptance criteria before an independent person
opens a NEW exam. Training cross-validation is still reused training evidence;
it cannot establish generalization to untouched observations. Previously
consulted observations cannot become that exam. The unopened new exam must
check spatial and time patterns and travel times where available, with
thresholds agreed beforehand. A failed exam is reported and stays failed;
revision requires a new development cycle and another unopened examination.
No result in this lane accepts v25p, chooses N as calibrated, or displaces D
as the owner's development reference (DECISIONS.md, point 4).
