# Reported lights

> **Chief engineer's check (1 January 2027).** I measured the distance from every reported place to the nearest light in map v25p with a separate script.
> No light within 280 m, so really missing if the place is right: R16 11-р сургууль (place sure), R28 ХААИС, R40 Гэмтлийн эмнэлэг, R43 Хайлааст (places likely). R22 Бөхийн өргөө: a light 164 m away, unclear.
> R26 Бөмбөгөр is NOT counted as missing: our map has a light 47 m away. 24 of the 52 names could not be placed by a computer; a local person could.
> Test of a light at Хайлааст: stopped on purpose at 9 of 80 city runs. Our map probably has too many lanes there (`../lane_counts/`), so the runs will be repeated on a corrected map, if one passes.
> What can be said now: with a light the lifts AT the crossing end in every test, but two of three ASSUMED programmes move long jams to the next roads. The real programme is UNKNOWN; none is recommended.
> SOFTWARE TEST; no simulation has passed an exam.

Every simulation here is a **SOFTWARE TEST**, not traffic in Ulaanbaatar.
No simulation here has passed an exam. This folder is a reviewable experiment.

Facts use these labels: **VERIFIED** means checked against a named file or
command; **MAPPED (OpenStreetMap)** means supplied map data; **REPORTED** means
the supplied public-source extract says it; **ASSUMED** means a modelling choice.
Unknown remains **UNKNOWN**. A reported light does not establish its location,
current condition, or programme. No closed traffic counts or exam data are used.

VERIFIED (`../../DECISIONS.md`): N uses building trip ends and is experimental;
D uses main-road trip ends and is the owner's development reference. Keep
their results separate. The number in a family name identifies its learning
seed; each supplied morning also has its own SUMO seed.

`audit.py` locates reported names using explicit, reviewable search rules.
`evidence/audit.csv` retains every report, including the removed light.
`evidence/unattributed.csv` checks main-road controllers against source tags.
`QUESTIONS.md` records ambiguous matches for a local person.

`patch.py` changes the target junction's type and adds a controller and signal
references to its existing turns. Roads, lanes, internal paths, priority request
tables and every other byte stay unchanged. A checksum is a file fingerprint;
the byte proof compares the original and patched text without rebuilding roads.
Generated city maps are temporary, reproducible files, not kept evidence.

A controller is one clock shared by a group of light signals.
A static controller follows fixed times; an actuated controller changes green
times in response to cars. The neighbouring controllers' 90 s cycles are nominal.
A movement is a lane-to-lane turn. A phase is one set of light colours. A cycle
is the time before that sequence repeats. `G` is priority green; `g` is green
while giving way; `y` is yellow and `r` is red. A foe is a potentially conflicting
path. All-red is clearing time between incompatible greens. The three programmes
and their safety rules are recorded in `PLAN.md`, including the original choices
before demand runs and the later clock correction.
An optional west-side right turn keeps yielding green during other phases.
The reported western location and the real timings remain UNKNOWN.

The clock check found that original equal 12.5 s greens execute as 12/13 s.
Their 14 cut-out results are retained in `evidence/retired_equal/`. The corrected
equal programme uses whole-second 12 s greens and moves the spare half-second
to clearing time. PLAN.md records this technical correction before its new
demand runs; neither results nor delay selected its timings.

`runner.py` runs one simulation at a time, checks memory, saves each completed
result atomically and refuses stale results. `probe.cpp` uses the installed
SUMO library inside one process because local network sockets are unavailable.
No package is installed. All simulation subprocesses have a 1,190-second limit
and one thread. A lock prevents overlapping invocations of this runner.
The supplied teleport setting is reproduced unchanged as a diagnostic, never
used as a repair. City trips and seeds are matched, and no city demand is dropped.

A seed fixes the simulator's random draws. A cohort is a fixed group of cars;
the crossing cohort contains every car whose planned route visits the crossing,
including cars that never reach it. A saved result is stale if its recorded
inputs or code no longer match. Each finished result is saved as one whole file,
so an interrupted write cannot be mistaken for a completed result.

A cut-out retains contiguous local visits from learned routes, using their
recorded arrival times at the boundary. It has open boundaries, so its results
cannot establish city effects. A bound gives the smallest and largest value
still allowed by missing observations. Unfinished trips have no finite upper
bound on eventual delay. Learning days are related, not independent mornings;
the owner's independent-morning acceptance exam cannot pass on this corpus.
Single-edge boundary fragments contain no crossing turn and are excluded;
they can still affect boundary queues. `evidence/cut_boundaries.csv` shows
every excluded-fragment and unreached-boundary count. This is an ASSUMED local
boundary choice, never a reduction of the original city route files.

Run from the repository root, without parallel commands:

```sh
python3 city/micro/network/reported_lights/audit.py
python3 city/micro/network/reported_lights/patch.py
python3 city/micro/network/reported_lights/patch.py --west-right
sh city/micro/network/reported_lights/build.sh
python3 -m pytest -q -p no:cacheprovider --basetemp city/micro/network/reported_lights/work/pytest city/micro/network/reported_lights
python3 city/micro/network/reported_lights/smoke.py
python3 city/micro/network/reported_lights/smoke.py --west-right
python3 city/micro/network/reported_lights/clock_check.py
python3 city/micro/network/reported_lights/runner.py --budget-seconds 10800
python3 city/micro/network/reported_lights/analyse.py
python3 city/micro/network/reported_lights/locations.py
python3 city/micro/network/reported_lights/verify.py
```

The runner resumes completed work and uses a persisted three-hour experiment
budget. Read `RESULTS.md` for outcomes and `REPORT.md` at repository root for
commands actually executed. Files in `work/` are regenerable scratch products;
only this folder's own scratch files may be removed. Kept evidence must stay
below 2 MB, and all products below 400 MB.

Run the ordinary isolated checks before the demand runner. Repeating `patch.py`
checks an existing product rather than rewriting it, so a restart keeps stable
fingerprints. The report's source list and the current-light claim are dated;
the removed crossing remains unresolved when the mall alone is insufficient.

Run `verify.py` after the runner exits. It checks saved input/code fingerprints,
matched cars/seeds/routes, safety records and storage/time limits without
starting SUMO. It also records the supplied additional-file and installed-library
fingerprints. Keep `work/` when resuming an interrupted experiment; deleting
and rebuilding products may change their file fingerprints and requires fresh
result validation. The primary matrix uses `day_016`–`day_020` only. The supplied
extra chance seeds remain a separate, unrun sensitivity check.

The self-review is recorded in `REVIEW.md`. Use `clock_check.py --force --timeout 60`
for fresh clock measurements; the default reuses matching saved checks. Isolated
checks accept `--timeout 60` for a shorter review limit. Neither option changes
the demand-study pass rules. A completed matrix is still unavailable.

Safety checks now charge their time automatically through `safety_budget.py`,
including failed runs. If one is interrupted, rerun that safety check first;
it charges the stored deadline before starting. Cached clock checks do not
start a simulation. The 60 s review limit is shorter than the demand-run limit.
