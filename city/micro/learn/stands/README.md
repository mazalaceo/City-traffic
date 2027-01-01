# Count five-minute stands

VERIFIED (`evidence_final/*/validation.json`): both counters preserve every
car's trips, routes, exit times and lifts on the tiny map, a real-map cut-out,
and the complete supplied D_s42 day_016 morning. The city also matches its
saved source. The pipe is selected by recorded cost; see `choice.json`.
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

VERIFIED selected method (`counter.py`): normal SUMO writes per-second FCD
(floating car data) into a pipe. A pipe passes bytes directly to a reader,
without storing the full recording. Precision 17 avoids rounding across the
speed threshold. The reader tracks compact slow spans on each road, then
splits them at lift times from the completed log. This handles instant
reinsertion without relying on a missing frame. The final result is ready
after SUMO closes successfully; temporary spans are then deleted.

VERIFIED alternative (`probe.cpp`): libsumo, the installed simulator library,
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
python3 city/micro/learn/stands/validate.py tiny --output city/micro/learn/stands/evidence_final
python3 city/micro/learn/stands/validate.py cutout --output city/micro/learn/stands/evidence_final
python3 city/micro/learn/stands/validate.py city --output city/micro/learn/stands/evidence_final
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
python3 city/micro/learn/stands/pack.py city/micro/learn/stands/evidence_final/city
```

## Spread and limits of interpretation

ASSUMED plan (`PLAN.md`): replay the 15 supplied D_s42 cases sequentially,
with each source header's seed and output devices. These are five learned
days with three seeds each, not 15 independent mornings. Every source trip
attribute and lift must agree. Source routes/exit times exist only for the
five learned days; absent chance route evidence is UNKNOWN.

```sh
python3 city/micro/learn/stands/spread.py --output city/micro/learn/stands/spread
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
