# Plan fixed before simulation

SOFTWARE TEST only. No microscopic city simulation has passed an exam.
MAPPED means OpenStreetMap-derived geometry in v25p, not street evidence.
VERIFIED means checked from a named file or a repeatable software check.
REPORTED means a report; ASSUMED means a study choice. UNKNOWN stays unknown.

## Inventory and assumptions

Use only v25p/working.net.xml.gz and v25p/routes.rou.xml, read only.
Passenger permission is SUMO's passenger class. Count direction `t` separately;
do not study or remove those turns. For other connections, compare the last
nonzero segment of the incoming lane with the first of the outgoing lane.
ASSUMED sharp = absolute heading change at least 150 degrees. Kind b = sharp
and absolute sideways displacement below 8 m. Kind c = sharp with at least
8 m sideways displacement; this is a screening label, not proof of room.
Displacements use incoming heading, from incoming lane end to outgoing start.
Street identity apart from SUMO's `t` is UNKNOWN: differing edge ids alone do
not prove differing physical streets. Report this limitation explicitly.
Count edge-pair occurrences in every assigned vehicle route, not lane choices;
lane use is UNKNOWN. Repeated lane rows share the edge-pair count.

Measure internal path stored length and polyline length; follow every internal
split. Radius = minimum circumradius of three successive noncollinear internal
shape points (including points across a split). Straight triples have infinite
radius. This is a geometric screen, sensitive to rounded points, not a steering
simulation. ASSUMED ordinary body 5 m long, 1.8 m wide. ASSUMED kerb turning
diameters 9, 10, 11, 12 m: compare centre path radius with diameter/2 - width/2
(3.6, 4.1, 4.6, 5.1 m). Wheelbase, overhang and tyre path are UNKNOWN; this
comparison cannot establish street legality or a full swept driving envelope.

## Isolated comparisons

Choose 20 used kind-b lane connections without replacement, sorted before
sampling with Python random seed 20270102, plus the named case if not selected.
Preserve each crossing's paths, request tables, lights, turns and priorities;
make outer endpoints dead ends. Extend incident lane ends away from the crossing
to at least 150 m of entrance/exit room, retaining the inner geometry. These
extensions are ASSUMED laboratory boundaries and are identical across variants.
Use a through connection (`s`) which the turn yields to, preferring the named
through movement at the named case; otherwise choose the nearest through path.
If no through path exists, record that failure, never replace the sampled turn.

ASSUMED gaps 2, 4, 8 s, twenty seeds 61001..61020. One turning car at 12 s,
through cars at fixed scheduled gaps from 0 to 58 s; end at 100 s, step 0.2 s.
Same routes and random seeds for every variant and its no-turning-car control.
No city run. One simulator, one thread, at most 20 minutes per process; check
`free -m` for 4000 MB available before each process; wait if unavailable.
Disable teleports as a diagnostic safeguard, not as a repair; collisions warn,
and do not remove cars. Use SUMO junction collision checking and save warnings.
Save one completed run atomically before starting the next. Resume only when
code, maps, routes and options match. Keep all products below 100 MB.

Compute the turning car's rectangle from front bumper, heading, length and
width at each sampled instant. Test intersection with the selected through
lane ribbon and with through-car rectangles; distinguish stopped (<0.1 m/s)
from moving. Compare with SUMO collision records, including disagreements.
Record clearance time (front entering internal path to rear leaving), failures
to finish, waiting to enter (`departDelay`) and road delay (`timeLoss`) separately.

## Repairs and pass rules, fixed before results

Try equal-status alternatives, never rank by delay/flow:
1. Move the internal waiting point earlier along the same path, with a 5 m
   body geometrically clear of the selected through ribbon if such a point exists.
2. Keep the turn and wait before the crossing: remove its internal split and
   continuation permission, retaining its entire path and all other request bits.
3. Move a service endpoint only if supplied map evidence uniquely supports a
   crossing position. If evidence cannot establish it, mark NOT TESTED/UNKNOWN.

Structural gate: no other external road, lane, connection, priority, light,
request bit or turn path changes, apart from common boundary extensions.
Every no-turn control must have zero collisions and finish all through cars.
Every tested repair must finish all cars, have zero collisions, zero body
overlap with through cars and zero stopped intrusion into the selected through
lane, across every gap and seed. Any failure rejects it for this laboratory;
no gate is weakened. Report geometric intrusion separately from actual overlap.
No successful experiment authorizes a city map or turn deletion.

ASSUMED expectation: the named case has a foe entry but an unsafe waiting
position. Waiting before entry may avoid its collision, while preserving an
unrealistically tight path. Random sample results may be null or mixed. A
minimal made-from-scratch pytest must distinguish the mechanism from missing
foes. Inventory all main-road exposures to that geometric mechanism, sorted
by modelled uses; untested collision occurrence and street permission UNKNOWN.

## Measurement correction before the full grid

VERIFIED pilot: eighteen named-case runs at seed 61001, three gaps, three
variants, with controls, are retained in pilot_runs. FCD showed a waiting-car
angle of 72.69 degrees, not the local segment tangent. Evaluate static waiting
bodies using the chord from the path position 5 m behind the front to the front;
this accounts for the approach still under the car. The full grid will use this
correction, and also separate stopped versus moving body overlaps. Pass rules,
sample, gaps, seeds and demand are unchanged. Pilot failures are not discarded.

VERIFIED boundary pilot: the 100 s window truncates otherwise ordinary trips
on low-speed arms. The interrupted batch is retained in horizon_pilot_runs.
Before the replacement full grid, set end time deterministically to
ceil(120 + through-route free travel time + turning-route free travel time),
using stored lengths / speeds including internal paths. This allows the last
through car (scheduled no later than 58 s) to clear and then the turning car to
finish, plus 62 s reserve. This is a measurement correction, not an assumed
improvement in traffic. Completion and all safety gates remain mandatory.

VERIFIED interaction check before replacement full grid: closest through paths
can share the turning car's incoming lane and merely follow it. Prefer an
independent incoming lane before comparing yield bits and distance. Keep the
same random sample. Case 17 has no independent direction-s connection, so keep
its following-traffic test, clearly labelled; an independent-through experiment
there is NOT AVAILABLE under the no-other-turn-change gate. Earlier 875 saved
runs are retained in selection_pilot_runs. Count this as a scope limitation,
not evidence that its geometry is safe. Main-street exposures exclude the same
incoming lane because car following protects that interaction; report that
exclusion separately. Other geometry-only intrusions remain screening hits.

VERIFIED geometry check before replacement full grid: the named internal path
is almost straight across the street, with abrupt heading changes at both ends.
Its internal three-point radius alone is misleadingly large. Retain that raw
measurement, add both endpoint heading jumps, and add the necessary bound
R_min <= drawn path length / absolute heading change in radians. This follows
from total curvature >= heading change and curvature <= 1/R_min. It assumes
the incoming/outgoing headings must be joined within the stored internal path.
Use the smaller of this upper bound and the three-point radius for the diameter
sensitivity screen. This does not prove a real street manoeuvre impossible:
available kerb space, wheelbase and extra steering outside this path are UNKNOWN.

## Further minimal mechanism check

ASSUMED diagnostic hypothesis, before its runs: a through vehicle leaving its
internal lane near the turn can expose a body-clearance problem. In the
hand-written narrow two-movement fixture only, extend the internal designation
10 m along the existing outgoing centreline and shorten that outgoing lane by
10 m. Keep the joined through geometry, total length, speeds, turns and request
bits unchanged. Use the waiting-before-entry turn, gaps 2/4/8, seed 61001, and
no-turn controls. Expect fewer collisions if this boundary contributes; equal
counts are a null result. Check equal joined centreline and total length, zero
control collisions and all cars finished. This is a mechanism counterexample,
not a proposed repair: it changes a different road's internal boundary and
therefore cannot pass the candidate structural gate.

## Schema correction before the final replacement grid

VERIFIED implementation review: the runner explicitly disabled XML schema
validation and laboratory maps omitted required location metadata. This was
an implementation error, not a change to the comparison pass rule. Retain the
interrupted records in validation_pilot_runs. Copy original location metadata
into every laboratory, add location metadata to invented fixtures, validate
all maps and every generated demand file against SUMO's installed local XML
schemas, and use local runtime validation (no network). Rerun the entire grid.
Geometry, demand, seeds and safety gates remain unchanged. The final report
must distinguish these invalid-input diagnostics from the final checked grid.

## Short-path clearance measurement, before its extra runs

VERIFIED primary observations: case 12's 0.8 m path has three missing baseline
entry/clearance observations at 0.2 s sampling. Keep those UNKNOWN values.
ASSUMED additional measurement: run its baseline at 0.05 s steps, all twenty
seeds and gaps, with controls. Its unchanged move/before files have the same
map hash; do not claim these extra baseline runs are extra repair comparisons.
Expect every clearance to be observed because 0.8 m / 4.17 m/s exceeds 0.05 s.
Measurement pass rule: 60/60 turning clearances observed, all cars finish, all
60 controls have zero collisions. Record body overlaps and collisions, but
never replace primary safety verdicts with the finer-step outcome. The finer
integration step can itself change trajectories, so keep its results separate.
