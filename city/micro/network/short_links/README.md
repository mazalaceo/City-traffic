# Short roads swallowed by junction drawings

Every simulation outcome here is a **SOFTWARE TEST**. No simulation has passed
an exam; these results do not measure traffic in Ulaanbaatar.

Read `PLAN.md` before running anything. `RESULTS.md` records failures as well as
successes. `evidence/` holds small tables and fingerprints. `.work/` holds
reproducible maps, schedules and temporary recordings; it is not evidence to
keep. Only this folder and the requested root report are written.

Fact labels: **VERIFIED (named input or command)** means checked in software;
**MAPPED (OpenStreetMap)** means a map claim, not a street observation;
**REPORTED** means someone else's published observation; **ASSUMED** means a
modelling choice. Physical facts without evidence remain **UNKNOWN**.

An edge is one direction of a road. A lane is one line of vehicles. Internal
lanes are paths inside junction outlines. A movement joins an entry lane to
an exit lane. A light programme specifies successive lamp strings; `G` has
priority, `g` gives way, and `r` stops a car. A seed fixes random draws.
A cut-out retains a small group of junctions and their incident roads; outer
ends become dead ends. Removing the surroundings can remove the original jam.
A lift means SUMO removes a stuck or colliding car. It is never used as a repair.
A fingerprint is a SHA256 file checksum. A sparse patch stores just replaced
XML elements, so large city maps can be recreated without retaining copies.

ASSUMED inventory rule: an incident motorway, trunk, primary or secondary,
including its `_link` class, makes a junction touch a main road. Each direction
is listed separately; morning demand counts each car once per directed edge. Lane widths come from explicit lane attributes, then
edge-type attributes, then SUMO's 3.2 m default (an assumption about reality).
The source logs identify the lane of a lift, but not its position along it.
The inventory therefore reports lower/upper counts within 50 m: definitely
within range for every point on that lane / possibly within range for some
point. It never calls a downstream-junction proxy an exact lift position.
These bounds use the logged lane centreline; lift coordinates and lateral
displacement were not recorded. They are conditional geometric bounds.
Counts over overlapping neighbourhoods must not be added; union shares count
each source event once. Learned mornings are repeated SOFTWARE TESTS, not
independent samples from the street.

ASSUMED local demand: retain every contiguous visit of every learned route to
the cut-out, including one-edge visits and repeat entries. Keep the original
scheduled departure time. A truncated entry starts at position zero, with
SUMO's default entry lane and speed; original endpoints keep their attributes.
This deliberately exposes boundary uncertainty. It does not reproduce the
city arrival process. The predeclared TODAY reproduction gate decides whether
these cut-outs can judge either proposed drawing.

Delay bounds refer to completion of all scheduled local visits. Finished cars
contribute observed elapsed time minus an ASSUMED full-edge reference: map length divided by
map speed, summed over the local route. This is not SUMO timeLoss or a street
travel-time measurement. For unfinished
cars, elapsed delay so far is a lower bound and the upper bound is unbounded.
Cars not inserted are included. Stop counts use continuous speed below 0.1 m/s
for at least 300 s anywhere, including internal lanes; cars still waiting to enter are
reported separately. Overlap checks use the existing `checks` rules unchanged.

Run from the repository root with `DATA` pointing to the supplied data root:

```
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/pylib python3 city/micro/network/short_links/study.py --data "$DATA"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/pylib python3 -m pytest -q -p no:cacheprovider --basetemp city/micro/network/short_links/.work/pytest city/micro/network/short_links
```

Runs are sequential, one thread, with a 1,190 s process timeout. A memory check
requires 4,000 MB available before each simulation. No network or installation
is used. Detailed commands and observed outputs are in the root `REPORT.md`.

The width construction uses a street-width rectangle oriented with the widest
crossing approach for each connector. Multiple connector rectangles at one
node are combined. The 20-degree crossing filter, centring those rectangles
on model nodes, and using the larger width where approaches differ are
**ASSUMED** geometric conventions, fixed before looking at traffic. They are
not surveyed kerbs or proof that this is the unique smallest possible outline.
Both the free straight segment and the actual converter-drawn lane must hold
7.5 m. Failure rejects this ROOM construction; a different physically sourced
geometry would need its own review and tests.

JOINED is tested against the full old movement set, including legal paths
that return to the central junction via different connector edges. A single
entry decision cannot copy two different lamp sequences on such a path.
Retaining a second red stop inside would allow waiting between the old gates,
contrary to the proposed no-waiting composition. This finding rejects the
specified construction; it does not prove every possible SUMO implementation
or every actual street layout impossible. The converter trials are labelled
rejected; their presence in `.work/` never makes them usable repairs.

To rerun only the final static audit after the preceding stages:

```
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/pylib python3 city/micro/network/short_links/study.py --data "$DATA" --stage audit
```

The audit makes zero-step loads of the original city and each rejected review
map, then checks edge-route translations for all fifteen supplied learned
mornings (N_s42, N_s7, D_s42). Edge-route translation is necessary but does not
replace lane-path, priority or light checks. Visuals in `evidence/*.svg` show
source geometry and the rejected trials, not street evidence.

Kept evidence stays below 2 MB. Large generated city maps, cut-out schedules,
recordings, and the compiled probe are temporary and removed after the audit.
The small patches can recreate all four **rejected review maps** without a
converter or traffic run. The source fingerprint must match exactly:

```
PYTHONDONTWRITEBYTECODE=1 python3 city/micro/network/short_links/restore.py --data "$DATA"
```

Here byte identity means the decompressed XML text outside the permitted
replacement elements, including its whitespace and order. Gzip packing and
its timestamp are not part of that claim. Incident roads retain source lane
counts, speeds, permissions and their outer endpoint; their local geometry
and lengths are permitted replacements. Source signal programme bytes remain
unchanged in the city patch. In particular, retaining those bytes does not
make a joined converter trial with a different controller valid: the city
load audit must pass separately.

Review correction: the ROOM trial has not been proved to be the minimum
outline needed by all mapped approaches. Its failure is specific to the
stated rectangles. The JOINED trial is an incomplete implementation, not a
proof that TASK is impossible. `REVIEW.md` checks every brief/work-rule point;
`REVIEW_PLAN.md` states the rerun expectations before execution.
The review recorder keeps later local long stops even after an earlier remote
one, resets the standing clock at missing samples, rejects duplicate trip
records, and separately counts visits with at least 300 s insertion delay.
The same-case lane screen was strengthened during the first audit; it is not
identical to the originally written pooled interpretation of PLAN.

For an interrupted demand batch, `study.py --data "$DATA" --stage demand --resume`
checks the saved command, map and route fingerprints and demand counts before
continuing completed corrected-recorder cases. It requires the same temporary
maps/schedules; it is not a general cache for old experiments or changed code.
