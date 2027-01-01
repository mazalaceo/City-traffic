# Ulaanbaatar offline map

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


### Current verification limits

VERIFIED (the complete test command in REPORT.md). The current run has 40
passing tests and three failed browser tests. Node checks cover 390 and 1280
pixels, including all five learned clips, lift-marker drawing commands,
sequential navigation and strict comparison refusal. Chromium is blocked
before opening a page by `shutdown: Operation not permitted`. Both installed
browser builds were tried. No real browser screenshots could be produced or
inspected. Phone layout and touch behaviour therefore remain unverified in
this environment. This limitation does not clear any simulation failure.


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
a traffic-validation exam. Browser and screenshot checks remain blocked.
