# Ulaanbaatar offline map

## Explore every car across the city

VERIFIED (`CITY_PLAN.md`, `city-proof.json`, `CITY_AUDIT.md`). The **Explore every
car · whole city** link opens `city.html`. The original model and all eleven
recordings still open as before. The new whole-city package is generated under
`.work/city/package/`, deliberately outside git. A fresh checkout also includes
the **five-minute district sample** link; this is an extract, not a new run.
Copy the complete generated package to share it, and open its `index.html`.
It uses local script files, no server, downloads, external fonts or network.
Real-phone file access depends on the browser, as with the older page.

ASSUMED controls. Drag or pinch the map, or use the zoom buttons. Road colour
shows mean recorded speed or whether standing cars are present. Grey means
no recorded cars, not a freely flowing street. At close range car rectangles
have their actual default simulator dimensions, five by 1.8 metres; the point
is the front bumper. Tap a car, enter its exact number (the `v` is optional),
or choose a random car currently on the recorded roads. Following centres
the camera until you drag or press **Stop following**. The solid route is
the route through the current road; dashed roads are still ahead. Start and
end are road endpoints, not building addresses. Departure is scheduled;
planned arrival is unknown because the input has no such field. Delay is
SUMO driving time lost plus entry delay. A removal is never interpolated.

ASSUMED queue definition: the largest contiguous standing group on one lane,
with adjacent front bumpers at most 15 metres apart. This excludes separate
lanes, even at the same junction. **Longest wait now** uses SUMO's current
continuous stop. The whole-city clock starts at 08:00 (as in the other recordings) by choice, not observation.
MAPPED (OpenStreetMap via v25p) road names are retained, including Mongolian;
missing names stay unknown. A mapped name is not translated or invented.

VERIFIED (source headers and replay proof). The selected D_s42 morning is the
middle of all fifteen lift counts, with folder names breaking ties. Every
trip outcome and ordered lift must repeat before packaging is allowed.
The original 300-second removal setting reproduces a known simulation fault;
it is not a repair. This is one SOFTWARE TEST, not a congestion comparison.
No conclusion about Ulaanbaatar traffic follows from it.

### Make and check the city recording

Set `DATA_ROOT` to the supplied read-only data root; run from the project root.
No installs or network are needed. The recorder checks `free -m` for at least
4000 MB, uses one thread and stops a run after 1190 wall-clock seconds.
Run these commands sequentially, with no other heavy process running.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 city/view/record_city.py "$DATA_ROOT/learned/D_s42" "$DATA_ROOT/v25p/working.net.xml.gz" city/view/.work/city/raw
python3 city/view/pack_city.py city/view/.work/city/raw "$DATA_ROOT/v25p/working.net.xml.gz" "$DATA_ROOT/learned/D_s42/day_019/routes.rou.xml" city/view/.work/city/package city/view/city_sample
python3 city/view/verify_city.py city/view/.work/city/raw city/view/.work/city/package city/view/city-audit.json --data "$DATA_ROOT/learned/D_s42" --net "$DATA_ROOT/v25p/working.net.xml.gz"
python3 city/view/build.py city/view
node city/view/test_city_browser.js city/view/.work/city/package city/view/.work/city/screens
python3 -m pytest -q -p no:cacheprovider city/view city/micro/viewer/tests
```

VERIFIED (`record_city.py`). Five-minute files are closed as soon as finished.
A completed run is reused only after checking every saved output fingerprint,
all source fingerprints, and the original trips and lifts again. An interrupted
run restarts from zero: completed pieces alone are not a simulator checkpoint.
It does not pretend to resume the simulator's random state from positions.
Partial output is never packaged. A fingerprint is a short identifier of file
bytes, used to refuse mixed inputs. The original header paths are obsolete;
the runner maps their basenames to the supplied data, refusing unknown options.

VERIFIED sharing command. `python3 city/view/build.py city/view/.work/city/share
--city-package city/view/.work/city/package` includes the whole recording and
the existing application with its eleven recordings, below 60 MB in total.
Open that folder's `index.html`, or its `city.html` for the explorer. The sharing
copy compresses the older frozen city JSON and restores the identical bytes
with a local script before starting the old app. The original checked-in JSON
stays unchanged. A unit test checks both Python and JavaScript restoration.
The combined copy omits the separate district sample. That extract lives in
`city_sample/` for tests and is under two MB. Use a fresh sharing folder.

### How reasons and pieces work

VERIFIED (`city_probe.cpp`, `city_queries.h`). The recorder queries the installed
SUMO library directly without a network socket. Position, lane, speed, heading,
route progress, continuous waiting time and driving delay are sampled every
two seconds. Every five seconds it queries each car stopped longer than ten
seconds, and its complete chain of close standing leaders. It also records
the simulator's pending departures. The raw query includes next route lights,
conflicting vehicles, the next connection, downstream cars, usable lanes and
lane-change flags. A leader is the car ahead; a conflicting car has a crossing
path, but is not necessarily blocking this car.

ASSUMED conservative evidence rules (`city_reasons.py`). A close stopped
leader leads to that car's reason at the same instant. A nearby red on this
car's route supports a red-light explanation. Giving way also requires a
closed route connection reporting a conflict and nearby cars to which SUMO
says this car must respond. No room requires a closed connection without a
conflict and inadequate recorded downstream space. Needing another lane
requires SUMO's blocked strategic lane-change flags and no continuation from
this lane. Multiple physical constraints may coexist; these queries are not
a simulator causal oracle. Unresolved, circular or missing chains stay unknown.
Unknown share counts unresolved roots among sampled stops over ten seconds;
pending entry counts are separate. The page shows evidence time and links
to the root car, conflicting car or red stop line. Reasons between queries
can be up to five seconds old; short new stops may not yet have an explanation.

VERIFIED (`city_codec.py`, `city_map.py`, `verify_city.py`). A piece stores successive numeric
differences separately for each car, then compresses them without losing data.
The browser loads nearby five-minute pieces and the selected car's route group,
then drops distant time pieces. Road lines are cached between canvas drawings.
Map shapes also use exact integer differences. The browser uses numeric road
and lane indices instead of raw source IDs; full IDs remain in raw evidence.
Every mapped road line, name, lane-to-road index and junction flag is checked
against v25p when the verifier receives `--net`.
Interpolation means moving smoothly between recorded points. The measured
midpoint errors, excluded lane changes/removals, and the 0.1 m coordinate
rounding are reported in `city-proof.json` and the page. There is no claimed
error bound for sharp turns, new departures or gaps between observations.

VERIFIED (tests and audit). The tiny simulated red-light queue checks a red,
standing leaders and pending entry against known construction. Separate made-up
query cases check yielding, downstream room, blocked lane changes, cycles and
ambiguity; these latter cases do not establish that a real simulator exposes
every cause. `CITY_AUDIT.md` checks distinct cars distributed over the city
morning against raw queries. `test_city_logic.js` runs without a browser.
`test_city_browser.js` is the strict reviewer command for file loading, phone
layout, first picture and 6000-car rendering. The rendering load is explicitly
synthetic and makes no traffic claim. If Chromium cannot start, that browser
claim remains unmeasured; Node cannot verify layout or frames per second.

VERIFIED (this round's commands; `REPORT.md`). Full regression: **54 passed,
4 failed** in 49.30 seconds. All four failures are browser startup failures:
`sandbox_host_linux.cc:41`, `shutdown: Operation not permitted`. No browser
check was skipped or weakened. The extra Node page test passes at simulated
1280 and 390 pixel widths, including local-script loading, cause links,
selection, route drawing, controls and 6000-car canvas commands. This does
not establish layout, real-phone operation, first-picture time or frame rate.
The independent raw-data check passes 7,616,729 position rows, 142,805 reason
rows, 9,034 pending-entry observations and 34 distinct audited city cars.
Unknown roots under the current rules account for 33.2% of 142,570 long-stop observations.
The combined app and whole morning fit below 60 MB; the district sample is
under 0.83 MB. Final measured totals and test results are in `REPORT.md`.

## Open it

Open `index.html` in a browser. On a phone, copy the **whole folder** first. If you received a zip, extract it. Use a browser that can open local HTML with neighbouring scripts. A file preview may only show a still page. The address should start with `file://`. You can go offline.

1. **Whole city (model)** starts with dots on routes. Pick a project, tap a road for its numbers, or choose **What changes**. Use **About** for the model's limits. Each dot represents several trips.
2. **Vehicle simulation (diagnostic)** pauses the city clock. Tap a numbered pin or the matching recording. Drag to move, pinch or use + and − to zoom. **Reset** brings all pins back. A pin with a plus count points to several recordings at the same location. Pick one from the list.
3. In the recording, tap a car to follow it. Drag the time slider or use **Step on**. Try **Jump to the first jam** in Ikh Mongol. **Back to recordings** returns to the map. Switch to the city to resume with your previous project, controls and zoom.
4. If a recording is missing, copy the folder again. Each file belongs with the manifest from the same build.

**SOFTWARE TEST**. No vehicle simulation here has passed an exam. The city model's checks in About apply only to that older model. A long stop may be caused by a light or by a simulation fault. The street situation is unknown.

## Make a copy to share

From the project root (the folder containing `city`), run

```sh
python3 city/view/build.py city/view/.work/offline
```

Open `city/view/.work/offline/index.html`. This command uses Python's standard library. It copies the bundled recordings and rebuilds both pages. To refresh the checked-in pages after editing the templates, use `python3 city/view/build.py city/view`. Keep the existing `index.html` as the source of the frozen city data. The script inserts the entire data script into the template unchanged. It never runs the city model.

To build a **different collection**, supply one or more ubtrace files after a fresh output folder. For example, if your recording is named `clip.json`, run

```sh
python3 city/view/build.py city/view/.work/my-map clip.json
```

A ubtrace is the simulator's recording of car positions and lights. Use trusted inputs and keep the generated files together. The manifest (`manifest.js`) is a small list of recordings. The browser reads only the selected `recording-*.js` files, using local scripts because browsers can block ordinary file reads. `viewer.html` is the shared player. Leave the filenames unchanged.

Each build replaces the list. It prepares all files in a temporary folder first. If an input is missing or invalid, correct the input and rerun the command. The old copy is still there. Use a new folder to avoid leaving old files in a copy you share.

## Reading the list

VERIFIED from the pilot commands and seed 42 ubtrace metadata. The included Ikh Mongol and Central Post clips use SUMO 1.29.0 and the pilot code at revision `3206136`. The **seed** fixes the simulator's random choices. **100%** means all demand from that junction's own input model. The clips cover five minutes and one minute respectively. The reported run totals cover the pilots' full runs. The map uses the locations in the recordings and the city map's conversion from latitude and longitude to metres.

ASSUMED demand comes from model estimates. See **What is real here?** inside each recording for the original VERIFIED sources, MAPPED OpenStreetMap details, REPORTED citywide statements and ASSUMED settings. See [the recording format](../micro/viewer/README.md) for optional fields. **Recording 3, the corridor (added in review).** Half of the cars, seed 44, minutes 08:49 to 09:09. It shows a FAILURE of the
simulation: three cars block each other inside a junction for good, and queues then fill the roads behind them. With the same map and
half of the cars, seeds 42 and 43 did not lock. To make it again, see `../micro/pilot/enebish/diagnostic_clip.py`.

Without coordinates a recording stays in the list only. Unknown shares and versions stay unknown.

## Test from the project root

Use the project environment with Python, SUMO, pytest, Node and Playwright. Playwright drives the browser including a 390 px touch screen. Run one test process at a time.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python3 -m pytest -q -p no:cacheprovider city/view city/micro/viewer/tests
```

If Chromium cannot start, the Node logic test can also run on its own. It loads the built scripts and supplies stand-ins for the screen and buttons. It checks calculations and drawing commands at both widths. It cannot check the actual layout or taps.

```sh
python3 -m pytest -q -s -p no:cacheprovider city/view/test_app.py::test_node_logic
```

## Place 1 plan before export

ASSUMED selection rule. Take the middle eight minutes of the scheduled 90 minutes,
seconds 2460 through 2939 inclusive, seed 42, in the order of variants/place.json.
This fixes the window by the clock alone. Keep every local trip, including those
still outside. Use the original bench requested for this SOFTWARE TEST.

ASSUMED expectation. The ban should change paths. The same scheduled car may be
inside at different times. Expect the known overlap failures described in
variants/RESULTS.md. Apply the full variants/README.md pass rule for the study
across all three seeds. Any failed check prevents a clean result.
For playback require matching full schedules (IDs, endpoints, departures and seed),
time samples and place, accurate counts at the same instant, explicit absences,
and refusal of an unrelated pair. Playback can show a failed run.

## Watch together

Open **Vehicle simulation (diagnostic)**, then **Compare**. The three Place 1 rules
are checked. Leave any two or all three checked and press **Watch together**.
Press **Play**. The time slider pauses all recordings. The speed control and
zoom buttons affect all maps. Drag to move them. Tap a car to centre each map
on that same ID. A solid line follows the recorded past and a dashed line shows
the rest of its path. **Absent now** means the ID is missing on that road map
at this moment. The player keeps looking for it. If the simulator removed a car and later returned it
(a teleport), the player follows its original ID again when it reappears. **Reset**
stops following.

VERIFIED from `export_place.py` and the SUMO output. Inside counts all cars
on the recorded roads. Waiting outside is the number due but unable to enter
at that moment. The longest stop is continuous time standing inside, including
any recorded part before this clip. The [format notes](../micro/viewer/README.md)
explain the fingerprint used to match schedules. The three older recordings
lack that proof and open separately.

VERIFIED from the study checks and SUMO output settings. The overlap warning
covers the Place 1 study including its southern junction, across rules and seeds.
An individual clip may show no overlap. Vehicle lamps were not recorded.
VERIFIED from AGENTS.md. The old bench map has speed errors.

ASSUMED. The display clock starts the run at 08:00. The middle eight minutes
start at 08:41. The left turn from road 494966350 gives way, has its own arrow or is
banned. A ban changes routes between fixed local trip ends. No rule is preferred.

### Rebuild the clips from scratch

From the project root set BENCH to the frozen bench directory. Use a fresh study
folder. The first command after the exports runs the full local study for all
three seeds. Keep the working directory unchanged.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 city/micro/variants/examples.py place "$BENCH" city/view/.work/place
python3 city/micro/variants/audit.py --routing-net "$BENCH/net.xml.gz" city/view/.work/place/study
python3 city/view/export_place.py city/view/.work/place/study city/view/.work/clips
python3 city/view/build.py city/view --place-clips city/view/.work/clips
python3 city/view/verify_place.py city/view/.work/place/study
```

VERIFIED from the scripts above. The audit rebuilds study inputs and checks
the accounting. The exporter checks the saved simulator settings in the
position and signal files against the run summary. The last command checks
the packed recordings against the raw files one second at a time. It counts
outside cars independently by subtracting actual starts from scheduled starts.
It also checks the travel endpoints, car positions, speeds, carried stops,
light states and totals. A successful file check leaves study failures in place.

### What we do not know yet

Choose **Unknowns**. Tap a pin or expand its place in the list. A line joins
a crowded pin to its point. VERIFIED from `build.py`. Each build reads rows
marked UNKNOWN in `micro/evidence/junction_facts.csv`. Questions at the same
coordinates share a pin. The CSV uses another name for Place 1. The coordinates
agree. MAPPED from the OpenStreetMap road cited in the CSV and the pilot
drawing in `micro/pilot/enebish/edges.edg.xml`. Road 356298483 meets junction
13533679509 at the merge before Баянбүрд. The build uses that link to locate
the corridor table. The coordinates come from the CSV.

ASSUMED suggestions for settling a question depend on its subject. Only
`micro/variants/RESULTS.md` supplies the related SOFTWARE TEST tables and
conclusions. SENSITIVE means a measurement changed across rules with separate
ranges. CANNOT TELL means the tests do not settle the difference. A lock is
a car or circle of cars stuck for good. Unknown street rules stay unknown.

### Review plan before repeating the study

ASSUMED. Repeat the same nine local runs and the same seed 42 window above.
Expect the original study failures and inconclusive checks to recur. Keep the
original pass rules. Separately, require the input audit to pass, the original
recordings to agree with the fresh output, and every count and light state in
the three clips to agree with the corresponding source second. Expect all
viewer tests to pass, including rejection of mixed files. A software test of
playback cannot clear a simulation failure.


## Learned v25p mornings

VERIFIED (the source logs, `learned-selection.json`, and `learned-proof.json`).
Recordings 7–11 add three places and two mornings without local lifts. All five
are twelve minutes long and retain 30% of the model's cars. They are SOFTWARE
TESTS. Map v25p is not accepted; real traffic and causes remain unknown.

| MAPPED place (OpenStreetMap via v25p) | VERIFIED local lifts in the N_s42 cohort | Recordings |
|---|---|---|
| Чингэлтэйн өргөн чөлөө / Chingeltei Avenue | 15 of 15 runs | 7 |
| Их тойруу / Самбуугийн / Ikh Toiruu / Sambuu | 3 of 15 runs | 8, then 9 |
| Их тойруу / Залуучуудын / Ikh Toiruu / Zaluuchuud | 6 of 15 runs | 10, then 11 |

ASSUMED display definition. “Jams here” means a logged car removal on a named
junction or its incoming roads. It includes every removal reason, not only
SUMO's reason named “jam”. “Calm” means no local logged removals over the full
morning; it does not mean no queues. These 15 runs are five N_s42 learned
mornings and two extra simulator seeds for each. They are related repeats,
not fifteen independent mornings, not the N_s7 cohort, and not street counts.
The selection and clock rules were written in [LEARNED_PLAN.md](LEARNED_PLAN.md)
before pictures or replay. No window was chosen by how it looked.

VERIFIED (the player and schedule fingerprints). Open a recording in the usual
list and press **Play**. Each learned clip opens paused at the declared first
second. The two paired places also appear under **Compare**. Different seeds
fail the unchanged matching rule. Choose **Watch jam then calm**, then **Next:
morning with no local lifts** in the player. The second recording starts at
the same model time of day. The return button offers the other morning again.
This is sequential playback, not evidence that the difference has a cause.

VERIFIED (exact replay and recorded positions). Pink squares mark the last
recorded front-bumper position of each locally lifted car, one second before
its removal. **Jump to the first jam** explains the actual logged removal
time and reason. Yellow rings still mean only a continuous stop over two
minutes (ASSUMED display rule). Leaving the recorded area and returning makes
a new car segment; it does not itself prove a teleport. Outside-area waits
and full-run overlap checks are unknown in these clips and are not invented.

### Reproduce and check

ASSUMED command setup. Set `DATA` to the supplied read-only data directory.
Keep the project root as the working directory. Run one command at a time;
the commands run four full schedules sequentially with a 20-minute timeout
per schedule and one simulator thread. The `--run` option limits a command to
one selected source run. It records nearby roads only. Every
original behaviour option must be recognized; unknown options stop the build.
A replay runs the same trip schedule again. Only recording outputs are
added. All source lift IDs, reasons, lanes and
times, and all trip attributes except the list of output devices must match.
The original 300-second lift setting repeats the failure; it is no repair.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 city/view/export_learned.py "$DATA/learned" "$DATA/v25p/working.net.xml.gz" city/view/.work/learned --run chance1000_19
python3 city/view/export_learned.py "$DATA/learned" "$DATA/v25p/working.net.xml.gz" city/view/.work/learned --run chance2000_16
python3 city/view/export_learned.py "$DATA/learned" "$DATA/v25p/working.net.xml.gz" city/view/.work/learned --run chance1000_16
python3 city/view/export_learned.py "$DATA/learned" "$DATA/v25p/working.net.xml.gz" city/view/.work/learned --run chance1000_20
python3 city/view/build.py city/view --learned-clips city/view/.work/learned
python3 city/view/verify_learned.py "$DATA/learned" "$DATA/v25p/working.net.xml.gz" city/view/.work/learned
python3 -m pytest -q -p no:cacheprovider city/view city/micro/viewer/tests
```

VERIFIED (`verify_learned.py`). The independent check unpacks the shipped
scripts and compares every car's position, direction, speed, lane and lamps,
car presence, carried standing time, signal movements, fingerprints and lift
markers against the replay and original sources. A fingerprint is a compact
identifier of the complete trip schedule, including cars outside the clip.
It includes the seed, so a different simulator seed cannot masquerade as a
matching schedule. Exact repetition is a software check; no clip has passed
an exam of real traffic.

VERIFIED (the four selected source folders). The supplied chance runs contain
logs and trip outcomes, not old car-position recordings. The positions and
lights shown here come from the checked replay. They can be checked against
that replay's raw output, while the original log and trip outcomes provide
the full-run repetition check. Matching them does not validate street traffic.

VERIFIED (export interruption, exit 137). The first long export command was
killed by the environment during the shared calm replay; the reason is
unknown. Its unfinished output was kept separately and was not shipped.
The same schedule was restarted from zero, with unchanged inputs and checks.
The exporter now frees the large map drawing before SUMO and supports one
selected run per command. Completed saved runs are checked again, including
all lifts and trip attributes, before their clips can be reused.


### What was checked

Checked on 1 January 2027: 22 tests here and 26 in `../micro/viewer`, all passed, with a real browser at 1280 and 390 pixels. That covers all five new clips, the pink marks, the change
between two mornings, and the refusal to run unequal mornings side by side. Pictures of two places (Чингэлтэй only on the wide screen, Залуучуудын only on the phone) and of Самбуугийн on both
were looked at by eye. Not tried on a real phone. Passing tests say that the app works, not that the simulation is right.

### Review repairs

VERIFIED (`check_recorded_sources`, `verify_learned.py`, and review tests).
Saved position-output settings must match the replay settings, including seed,
time window and original behaviour options. Replay headers must name the
supplied map and route files. Saved map and route byte fingerprints must still
match; a cached result without those fingerprints is refused. Use a fresh work
folder to repeat a run whose saved evidence is incomplete.

VERIFIED (the separate recording checker). The checker recalculates selection
and frequencies from all 15 logs, requires every selected clip exactly once,
and requires the complete local lanes, junctions and signal links. It rejects
duplicate lift markers and checks the one-second marker offset. Selection,
geometry and header parsing share exporter helpers; position and signal
comparisons use a separate loop. This is not a wholly independent parser or
a traffic-validation exam.

## Sceptical review repairs

VERIFIED (`REVIEW.md`, regression tests and REPORT.md). Exact chunk-boundary
interpolation, completed/removed route display, curved-road queues, drag
thresholds and stop-line links were repaired. Red links use the mapped
signal/link stop line; raw queries had stored the current lane end. Catalogs,
routes, reason labels/targets and unknown-share totals are now source checked.
ASSUMED historical route progress after a removal is uncertain and shown grey.
Queue gaps on external roads use distance along the mapped centre line; internal
lanes without road geometry retain the approximate spatial grouping rule.
UNKNOWN: browser acceptance and live known-answer tests for non-red causes
remain open. Candidate wording is deliberate, not evidence of a unique cause.

## Repair round: crossings, stops and the first view

MAPPED (OpenStreetMap via v25p): the city includes junction surfaces and turning
paths used by recorded cars. All junction surfaces are kept. Numeric differences
compress their coordinates without changing them. Yard/residential road types
fade at wide zoom; main roads have a wider display stroke. These are ASSUMED
drawing choices, not changes to road capacity.
VERIFIED: one repeat records downstream free space/tail speed, side neighbours,
stop-state flags, age and nearby walkers. All trips/lifts and position pieces
must match. `unknown-before.json` freezes a seed-2027 reservoir of sixty old
unknown observations. `UNKNOWN_REVIEW.md` contains the before/after table and
raw observations; cases were not resampled after viewing the result. Unknown
causes remain unknown even with priority traffic, walkers or cars alongside.
The extra sentence states only what was recorded.
ASSUMED: start at the centre, six kilometres across, at peak car count. Queue
markers and the street-named list cover the whole recording. Selection zoom
shows a five-metre car at least twelve pixels long. A dark front shows direction;
red rear marks show standing/slowing from sampled speeds, not recorded lamp bits.
Signal bars show recorded colours; grey means no colour was recorded at that
instant. Red links still jump to the mapped stop line. Fixed-text Mongolian
is machine-written and must be checked. Dynamic explanations remain English.
REPORTED (chief engineer, previous build): first picture 1.2/1.0 s and 57/50 fps
at 1280/390 px with 6000 cars. These measurements do not certify this revision.

VERIFIED (`UNKNOWN_REVIEW.md`): the frozen sixty old unknown observations now
contain 41 unknown, 12 without insertion space in their chosen next lane, six
red-light roots and one recorded yielding constraint. The chosen connection
matters: v32641 cannot use the free space in other lanes. Full-morning rule-based
unknowns fall from 42.95% to 33.20%; these are observed constraints, not unique
causal proofs. `audit_unknown.py` preserves the frozen file if it exists; do not
delete it to select a more favourable sample. The before file must be generated
before recording/rule changes when starting a different study.
