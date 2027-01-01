# Count five-minute stands

> **Chief engineer's note.** Kept here: code, small result files, every stand that was counted. Not kept: 150 MB of raw simulator output; the commands below make it again.
> Result in one line: on map v25p with main-road trips (30 % of the demand, 15 runs = 5 learned days x 3 seeds) 0-8 cars per morning stood 5 minutes and all drove on. Too few and too uneven to judge a map; a diagnostic only.
> SOFTWARE TEST; no simulation has passed an exam.

VERIFIED (`evidence_final/*/validation.json`): both counters preserve every
car's trips, routes, exit times and lifts on the tiny map, a real-map cut-out,
and the complete supplied D_s42 day_016 morning. The city also matches its
saved source. The pipe is faster for standalone measurement; native libsumo is selected
for the learner API to preserve ordinary output precision. Its extra city
check passed: every XML data attribute in tripinfo, routes and edge measurements
matches the source exactly; see `evidence_learner/validation.json`.
Every simulation result is a SOFTWARE TEST. No simulation here has passed an exam.

| VERIFIED city cost (`result.json`) | Plain | Pipe | libsumo |
|---|---:|---:|---:|
| Seconds, including count/save | 439.614 | 477.063 | 534.350 |
| Simulator peak KiB | 2209320 | 2211516 | 2233952 |
| Wrapper process peak KiB | 79644 | 80268 | 80268 |

VERIFIED limitation: these are single recorded costs on a shared computer.
They exclude later comparisons of complete route files. RSS is the operating
system's highest recorded process memory, including inherited memory; the
Python value can include earlier map preparation. Values are not isolated
counter allocations or additive physical memory. The declared expectation
that libsumo would cost less was NOT observed.

## What counts

ASSUMED definition (owner decision 3; `compare/README.md`): speed strictly
below 0.1 m/s, first-to-last slow samples spanning at least 300 seconds.
The first sample starts at zero: 301 samples one second apart span 300 s.
Intentional stops and creeping count. Road/lane changes preserve continuity.
A lift resets it even with immediate reinsertion. Every stand is listed;
each car contributes only once to the total. Entry waiting stays separate.
Exactness concerns sampled motion, not unobserved movement between samples.

VERIFIED (`tiny/plain/fcd.xml.gz`, log, tripinfo and libsumo waiting proof):

- Tiny `held` and `twice` have 300 sampled seconds with SUMO waiting time zero.
- `front` crosses e0 to e5 and SUMO waiting reaches 300: this case does not
  show a road-end reset. Untested reset rules remain UNKNOWN.
- `lift` has 300 slow samples, t=12 through t=311, spanning 299 s. It is
  lifted at t=312; SUMO waitingTime is 301. It correctly does not qualify.
- The exact-0.1 test has at least 301 samples at exactly 0.1 m/s: zero stand
  cars but one lift. Normal SUMO and libsumo agree on every trip field.

VERIFIED consequence: built-in waiting and lifts cannot replace this counter.
City day_016 has zero qualifying stands and eight lifts under the requested
sample definition. That null result is not a claim about physical city waits.

## How it works and what is saved

VERIFIED standalone method (`counter.py`): normal SUMO writes per-second FCD
(floating car data) into a pipe. A pipe passes bytes directly to a reader,
without storing the full recording. Precision 17 avoids rounding across the
speed threshold. The reader tracks compact slow spans on each road, then
splits them at lift times from the completed log. This handles instant
reinsertion without relying on a missing frame. The final result is ready
after SUMO closes successfully; temporary spans are then deleted.

VERIFIED selected learner method (`probe.cpp`): libsumo, the installed simulator library,
steps the same configuration and queries each car every second without a
socket. It reads lift events directly and writes qualifying stands. Neither
method sets speed, route, lights or driver rules.

VERIFIED `stands.jsonl` fields, one JSON object (plain-text record) per stand:
`car`, `start`, `end`, `road_start`, `road_end`, `closed_at`, `ended_by`.
Start/end are first/last slow samples, inclusive; their difference is the
measured span. `closed_at` is the first fast sample, lift, arrival, removal
or window boundary. Reasons: `drove on`, `lifted`, `end of window`; an
unexpected non-arrival disappearance is honestly `removed`. A creeping
arrival ends as `drove on`. Internal junction roads are included.

VERIFIED `outside.json`: cars with entry waiting, seconds and `never_entered`.
Those seconds never enter a stand. `result.json` gives unique-car/event totals,
lifts, runtime, memory and checksums. A checksum is a fingerprint of file bytes.
`spans.tsv.waiting.tsv` is libsumo's small diagnostic: car, sample time, stand
start, first/last road and SUMO waiting time. Baseline stand totals in validation
summaries are null (unmeasured).

## Use and repeat safely

ASSUMED usage: repository root, one simulation at a time, the supplied read-only
data at relative `../../data`. No network or installation is used. Build first.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
sh city/micro/learn/stands/build.sh
python3 city/micro/learn/stands/validate.py tiny --output city/micro/learn/stands/fresh_evidence
python3 city/micro/learn/stands/validate.py cutout --output city/micro/learn/stands/fresh_evidence
python3 city/micro/learn/stands/validate.py city --output city/micro/learn/stands/fresh_evidence
mkdir -p city/micro/learn/stands/.pytest_tmp
python3 -m pytest -q -p no:cacheprovider --basetemp city/micro/learn/stands/.pytest_tmp/all city/micro/learn/stands
```

VERIFIED selected API: `runner.run_sumo(net, route_file, day_dir, begin, end,
slice_s, seed, teleport_s)` takes the same eight positional arguments as
`learn/simulate.py::sumo_command`, leaves ordinary learner outputs plus the
stand files, and returns elapsed seconds. It supports fixed routes; the
learner's in-trip TraCI route controller is not implemented here.

```python
from city.micro.learn.stands.runner import run_sumo
```

VERIFIED API continuation: `api_inputs.json` is saved before starting;
`api_done.json` follows successful counting and fingerprints of every learner
output. Calling again returns the saved elapsed seconds only if all inputs
and outputs match. A partial morning repeats with the same trips/settings;
changed completed output is refused. The lower-level `counter.run_sumo`
accepts an explicit method/wall limit; `execute(command, day_dir, begin, end,
method)` accepts an already-built normal command (`pipe`, `libsumo`, `plain`).

VERIFIED guards: `free -m` must show at least 4000 MB available. Only one-second
steps and one SUMO thread are supported. The watchdog stops only this run's
process group after at most 1190 s. The caller keeps demand within the allowed
share and avoids other heavy work. Source teleport settings are retained;
no teleport, jam or impatience option is introduced as a repair.

VERIFIED comparison continuation: frozen input/output hashes govern reuse.
A changed checker rechecks saved output; changed simulation/counter input
requires a fresh directory. The extracted cut-out fixture is frozen after
`selection.json`; choose a fresh directory for new geometry or source.
An input sidecar covers a stop while final result metadata is being saved.
New methods compare every numeric trip attribute exactly at precision 17.
The source prints precision 2: clock times still compare exactly; timeLoss
uses millisecond half-up, while float fields use ordinary float formatting.
That distinction is tested and checked across every source car. No arbitrary
comparison tolerance is added. Construction failures remain in `FAILURES.md`.

VERIFIED lossless storage (`pack.py`, including corruption/restart tests):
after the city passes, its six large trip/route XML files can be kept as gzip.
`packed.json` preserves original and compressed hashes. Every original byte
is checked before its plain copy is deleted. Rechecking/resume accepts gzip
and still checks the original-byte hashes. The learner API does not pack or
remove its normal outputs.

```sh
python3 city/micro/learn/stands/pack.py city/micro/learn/stands/fresh_evidence/city
```

## Spread and limits of interpretation

ASSUMED plan (`PLAN.md`): replay the 15 supplied D_s42 cases sequentially,
with each source header's seed and output devices. These are five learned
days with three seeds each, not 15 independent mornings. Every source trip
attribute and lift must agree. Source routes/exit times exist only for the
five learned days; absent chance route evidence is UNKNOWN.

```sh
python3 city/micro/learn/stands/spread.py --output city/micro/learn/stands/fresh_spread --city city/micro/learn/stands/fresh_evidence/city
```

VERIFIED runner behaviour: each finished case is saved and fingerprinted,
then `mornings.csv` and `summary.json` are rebuilt. Repeating the command
continues unchanged completed cases. Raw daily edge/route/trip files are
removed after validation; small stand/outside files and proof summaries stay.
A stop loses only the unfinished simulation. Day_016 reuses the validated pipe
case. Delay/unfinished counts use the matching source at its saved precision,
consistent with `compare/README.md`, over every scheduled car.

ASSUMED interpretation: pooled ranges, per-day seed ranges and spread of the
five day means are descriptions of this supplied set. Standard deviation is
spread around the mean; CV divides it by the mean. Pearson correlation measures
a straight-line association, establishing neither cause nor independence.
Zero-denominator CV/correlation stays null. Delay lower/upper bounds include
entry waiting, lifted, unfinished and never-entered cars. No limit is proposed.

MAPPED (OpenStreetMap): cut-out roads/coordinates are from v25p within 500 m
in each direction of junction 1241686782. ASSUMED fixture: original departure
times and each touching car's first contiguous local passage. Tiny geometry,
vehicle lengths/speeds and stops are invented software fixtures only.
REPORTED (brief): complete supplied D_s42 city demand is the authorized 30%
share. Every supplied trip is retained; no full-demand run is performed.

VERIFIED progress utility: `python3 city/micro/learn/stands/progress.py` reads
only small output files. `reader_through_s` is a lower bound from a recently
written slow-span closure, not a completed simulation result. It reports saved
cases, current phase and owned file size without starting a simulator.

VERIFIED evidence convention: the three retained libsumo command records use
checkout-relative wrapper executable paths. SUMO arguments are unchanged.
Reproduce pipe runs through the Python runner, which creates/removes the pipe;
the saved SUMO argument list alone does not create that pipe.

VERIFIED tested scope: SUMO 1.29, fixed routes, one-second steps and windows
starting at zero. Fractional window starts and the learner's in-trip route
controller remain unvalidated; these tests do not claim support for them.

## Final SOFTWARE TEST results

VERIFIED (`spread/mornings.csv`, `summary.json`, `recovery.json`): all 15
source-preservation checks passed. All have 26,352 scheduled cars. Qualifying
stand cars per case: 0-8, mean 1.467, sample SD 2.532, CV 1.726. Lift events:
2-91, mean 19.4, CV 1.169. Lower-delay seconds: 114.154-134.502, CV 0.0476;
upper-delay seconds: 114.780-144.491, CV 0.0647. These are the five learned
mornings with three seeds each, not 15 independent mornings.

VERIFIED per learned day, seed range (mean), three cases each:

| Day | Stand cars | Lift events |
|---|---:|---:|
| 16 | 0-7 (2.333) | 8-91 (43.667) |
| 17 | 0-1 (0.667) | 4-32 (14.667) |
| 18 | 0-1 (0.333) | 3-28 (11.333) |
| 19 | 0-8 (3.333) | 5-19 (12.667) |
| 20 | 0-1 (0.667) | 2-28 (14.667) |

VERIFIED: the five day means for stand cars span 0.333-3.333, sample SD 1.304.
Pooled Pearson correlations: stand/lifts 0.622; stand/lower-delay 0.561.
ASSUMED interpretation: descriptive associations only; dependence, few days
and rare counts prevent an independent-morning claim. No limit is proposed.

VERIFIED: 22 qualifying car occurrences across cases, each one stand; 17 had
no lift in that case. All 22 stands ended by driving on, with observed spans
300-416 s. A driver can recur in another case, so these are not 22 globally
unique drivers. Example: day_018 v32188, t=3291..3591, drove on at 3592,
no lift. The counter captures recoveries that lift totals omit.

VERIFIED integration finding (`test_learner_inputs.py`): global precision 17
changes numeric edge speeds. ASSUMED risk: feeding those different values
back into learning can change later route choices. The selected native API
keeps original precision and passed exact ordinary-data equality on tiny
and city cases. Its extra city replay took 695.528 s; this is a separate
shared-host measurement, not a controlled comparison with the earlier table.
The standalone spread deliberately uses the faster pipe without feeding its
edge output into learning. No simulation/driver setting was changed to
improve movement.

VERIFIED historical completion: 17 tests passed in 7.01 s before this review. Repeating the spread command
resumed all 15 cases without simulation. Repeating `learner_check.py` reused
the API result and rechecked all original data. All measured runs remained
below 20 minutes (spread 441.515-745.048 s). Original XML is retained for the
extra native API proof; compressed XML is retained for the three-method proof.

```sh
python3 city/micro/learn/stands/learner_check.py --output city/micro/learn/stands/fresh_learner
```

## Sceptical review

VERIFIED (`review_results.json`, `REVIEW.md`): historical artifact checks were
rerun separately from current-code tests. Revised code intentionally refuses
to reuse the old execution fingerprints; they were not rewritten. The fresh
output examples above start new runs. To recheck retained history without a
city simulation, run `python3 city/micro/learn/stands/review_evidence.py`.

VERIFIED repair: saving a JSON record now syncs existing sibling files first,
then the temporary record, then its parent directory after atomic replacement.
Tests inject a failed sync and check ordering. UNKNOWN: actual hardware power
interruption recovery; no physical power-cut experiment was performed.
Unmeasured plain-run totals are now null even through the low-level API.
Malformed lift warnings and duplicate vehicle evidence are rejected. Fractional
window boundaries are explicitly rejected rather than allowed to fail later.

VERIFIED evidence limitation: raw trip/route outputs for most spread cases were
removed after the original checks. Their original preservation flags are
historical claims, not independently repeated per-car comparisons in this
review. Retained small-file hashes, source hashes, stand totals and source
aggregate delay/lift statistics can be checked again. The retained tiny,
cut-out, city and native API XML allow full direct comparisons.

VERIFIED review suite: all five pytest files rerun after repairs: 22 passed in 11.74 s. See REVIEW.md for the rule-by-rule audit and its resource exception.
