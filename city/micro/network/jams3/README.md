# Three remaining jams

This folder diagnoses three places without changing a map. All simulation
numbers are **VERIFIED SOFTWARE TESTS**, never measurements of city traffic.
No simulation here has passed an exam.

`PLAN.md` defines the questions, selection rules and failure rules before runs.
`RESULTS.md` explains the findings. Generated tables and small recordings live
in `evidence/`. The supplied data stay read only.

Fact labels:

- **MAPPED (OpenStreetMap)**: a tag in the supplied source, not checked outside.
- **VERIFIED (file or command)**: something actually read or measured in software.
- **ASSUMED / OUR CHOICE**: a modelling choice, including generated turn paths,
  priority rules and light timings unless a source supports them.
- **REPORTED**: a published claim. None is substituted for a local measurement.
- **UNKNOWN**: evidence is missing.

A lane is one line of cars. A turn connects an incoming lane to an outgoing
lane. An internal lane is a path inside a junction. A foe is a car whose path
could conflict; its presence alone does not prove that it stops another car.
A leader is the car ahead. A light programme is the sequence of green, yellow
and red signals. Capital G means priority green; small g means green while
giving way. An actuated light can change its phase length in response to cars,
so the sum of its nominal phase durations is not a measured cycle.

A seed fixes the simulator's random draws. A replay starts at time zero with
all original routes; only the recording is limited to a small place and short
window. Most lifts are SUMO removing a stuck car after 300 seconds in the supplied
experiment. One source lift is caused by a junction collision instead; it is
counted too. This diagnosis keeps the source settings only to reproduce the experiment.
It is never used as a repair.
Lift totals count events; the same car can contribute more than one event.

Demand counts planned route movements, including repeated visits. It does not
prove when a car arrives. Capacity means how many cars could pass under stated
assumptions. Saturation flow is the assumed hourly rate of a continuously green
lane. Observed discharge is what actually passed, which can be limited by
demand or blockage and is not automatically capacity.

Run commands from the repository root, with `DATA_ROOT` set to the supplied
read-only data directory. No downloads or installations are used. Each replay
runs alone with one SUMO thread and a 20 minute wall-clock limit. Output is kept
under 400 MB. Tests keep their temporary files inside this folder.

The Python TraCI interface needs a local network socket, which this sandbox
does not permit. `probe.cpp` uses the installed SUMO C++ library to make the
same read-only queries within the simulation process. `isolate.cpp` runs one
test car at a time. The small C++ files are compiled locally; nothing is
downloaded. `build.sh` runs the compiler once per file, sequentially.

```sh
sh city/micro/network/jams3/build.sh
python3 city/micro/network/jams3/diagnose.py --data "$DATA_ROOT"
python3 city/micro/network/jams3/replay.py --data "$DATA_ROOT" --output-dir city/micro/network/jams3/evidence/replays_new
python3 city/micro/network/jams3/isolation.py --data "$DATA_ROOT"
python3 city/micro/network/jams3/analyse.py --data "$DATA_ROOT"
python3 city/micro/network/jams3/audit.py --data "$DATA_ROOT"
python3 -m pytest -q -p no:cacheprovider --basetemp city/micro/network/jams3/.pytest_tmp city/micro/network/jams3
```

Run these commands in order, never alongside another simulation or heavy
process. The replay script refuses to silently reuse a failed validation and
reuses successful completed runs only when input fingerprints match. Legacy
validations lack fingerprints and are refused by the replay command; retain
them as evidence and choose a fresh output directory to run again. Its control prefixes continue at least until
one source city-wide lift can be checked, when the source contains a lift.
No additional area is recorded during that extension.

`REVIEW.md` checks every task and project rule, including partial answers.
`review_checks.py --data "$DATA_ROOT"` independently compares the fixed
`review_replays` and `review_isolation` outputs with the originals and sources.
Run it after the review reruns finish; its route-file checks are a separate
heavy read and must not run alongside SUMO.

`MAP.md` gives every lane turn and the evidence behind the map facts.
`DEMAND.md` gives each turn's learned demand and the limits of the capacity
screen. `WINDOWS.md` lists the individual cars and their observed dependencies.
`evidence/README.md` explains the recording fields. A checksum is a
short fingerprint of a file: it helps detect that a source changed. Python's
scripts calculate them without altering the source files.

A cache is a saved result reused later. Reuse is refused if inputs, the runner,
the probe, or saved output checksums differ. Older results without these fields
need a fresh output directory. A flow is XML describing many vehicles at once;
the route reader rejects it rather than silently undercounting demand.
An upper service bound is an optimistic maximum, not actual capacity. A low
load relative to that bound does not prove that a real queue can clear.
A censored stop began before the recording; its complete beginning was not
observed. A confound is another difference, such as different routes, that
prevents a comparison from isolating one cause.
Gap starvation means waiting a long time for a usable break in conflicting
traffic. The shared-lane screen counts trips forced to use a given group of
lanes; other trips may have alternatives. Neither term implies measured street
capacity or a verified explanation of every stopped car.
