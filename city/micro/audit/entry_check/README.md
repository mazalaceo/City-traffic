# Waiting outside a small map

## Chief engineer's summary (read this first)
**Question.** In many studies we cut a small piece out of the city map and let cars drive into it. If the road at
the edge is too short or too full, cars queue *outside* the piece. Did that waiting spoil earlier conclusions?

**Answer.** Of the 73 published sentences we checked, 62 stand, 9 need weaker wording and 2 are withdrawn (both were
already withdrawn: the "196 to 63 seconds" fall in `network/lane_counts/`). No rejected road change becomes accepted.
The provisional repairs 8 and 10 stay provisional: their overlaps did disappear, but "nothing gets worse" is a weaker claim. SOFTWARE TEST: no car-by-car simulation has passed an exam.

**What we learned about our own method.**
- Ten of the twelve junctions (all but 9 and 10) in `network/junction_repair/` were tested at full traffic with thousands of cars that
  never got in (for example 5,506-7,552 at place 1). Such a test shows faults (overlaps, locks) but says little about
  delay or about how many cars a junction can serve. Quarter-traffic tests of some places do not have this problem.
- The quiet-traffic result at Enebish is clean: all 4,150 cars enter in every run and waiting outside is under
  0.1 second, so its large difference in delay (122-130 s against 48-50 s) is not caused by the entrance.
- From now on every cut-out study reports waiting to enter and delay on the road separately, using `entry_guard.py`.

**Checked by the chief engineer.** All 432 runs had finished when the lane reached its token limit; packing,
`verify.py` and the tests were run afterwards (432 runs, 24 of 24 replays equal to the old records, 34 tests pass).
Three cases were run again and read with separate code: cars entered, never entered and both delays were equal to
three decimals. The STANDS / WEAKER / WITHDRAW labels are judgements, not measurements.
The nine weaker sentences now have a note at the end of their own document. `verify.py` compared the documents before
these notes were added; it needs the lane's work folder, which is not in the project.

## Full description

Every simulated result here is a SOFTWARE TEST. No simulation has passed an
exam. VERIFIED means checked against the named code or output; MAPPED means
OpenStreetMap, REPORTED means a published statement, and ASSUMED means our
choice. Missing observations stay UNKNOWN.

VERIFIED (`city/micro/DECISIONS.md:21`): D uses main-road trip ends and is the
development reference; N uses building trip ends and is the experimental
track. They remain separate throughout this audit. Neither is street data.

## Rule recorded before new runs

ASSUMED audit rule: reproduce each available main local case with its original
schedule, map construction, end time and driver options, at no more than three
seeds. Retain historical diagnostic samples unchanged; never make a smaller
sample for this audit. Separate waiting to enter (`departDelay`) from delay on
the road (`timeLoss`). Count cars that never entered, including their elapsed
outside wait. Compare actual entries in half-open five-minute windows, both
overall and by entrance. Each window includes its start and excludes its end.
Equality means exact counts in every window; any
difference is a failed equal-exposure check, even if total entries agree.
An entry is insertion at the boundary, not proof of arrival at the crossing.

ASSUMED expectation: the known short entrance will have large outside wait;
other local schedules may also change exposure between alternatives. A failed
exposure check weakens causal claims about delay or throughput. An observed
collision, overlap or lift remains a failure by that measure. This audit never
turns a rejection into an acceptance. Three seeds describe software behaviour,
not independent mornings or evidence about city traffic.

## Small guard

`entry_guard.py` has one public function, `entry_guard(trip_file, route_file)`.
It reads plain or gzip XML and returns totals for each starting road. A route
is the ordered list of roads for one car; an entrance is its first road.
Named and inline routes are supported. Missing, duplicate, ambiguous and
unmatched records raise an error. Write unfinished and undeparted trip records.
An end time in the SUMO XML header, or `end_s=...`, identifies due cars and
provides elapsed waiting for cars still outside. Such waits are lower bounds.

ASSUMED warning limit: mean accumulated outside wait above 60 seconds per due
car on an entrance says **ENTRANCE TOO SHORT OR TOO FULL**. One minute is a
screening choice, not a physical capacity or acceptance limit. It is far below
the reported 1,122-second fault, yet allows ordinary sub-second insertion
rounding. Also inspect maximum wait and never-entered counts: a low mean can
hide a few severely delayed cars. A warning cannot distinguish a short road
from a downstream queue or an oversubscribed schedule. No warning proves safety.

## Five lines of advice (ASSUMED)

1. Start upstream of the whole queue and the junction immediately feeding it.
2. Keep enough original road for queue storage and required lane changes.
3. Move the boundary farther upstream in a separately declared sensitivity test.
4. Keep every trip; compare five-minute entries at common physical boundaries.
5. Accept no boundary distance by metres alone: demonstrate stable inside results.

VERIFIED run commands and outcomes are in the root REPORT.md. The inventory
and conclusion table cite repository-relative file paths and one-based lines.
An unknown entrance length means the historical map was not retained; it is
never replaced with the length of an unrelated road or a city-wide minimum.

## Repeat and read

VERIFIED file roles: `INVENTORY.md` follows the entry writers and measurements;
`JUDGEMENTS.md` assesses published sentences; `MEASUREMENTS.md` and `RUNS.csv`
give new trip splits; `EXPOSURE.md` compares five-minute entries.
`EXCLUSIONS.md` records audit setup failures. Compressed
JSON evidence preserves commands, file fingerprints, every case measure and
the entrances with the longest individual wait and the highest mean wait.
Full per-entrance waiting maps stay in resumable scratch;
every overall entry window and matched per-entrance difference is kept. This
storage reduction does not change any check or the guard's full return value.
A fingerprint detects changed file bytes. A lower bound means time already
observed; a car still waiting can lose more time later.

VERIFIED code terms (`entry_guard.py`, `measure_runs.py`): XML is text with
labelled fields; gzip compresses it without changing the data. A checkpoint
is one finished run's saved record. A seed sets the simulator's random draws;
changing it can change behaviour while keeping the same scheduled trips.
A thread is one execution worker; these SUMO commands request one.

Run tests from the repository root, even without SUMO or the supplied data:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python3 -B -m pytest -q -p no:cacheprovider --confcutdir=city/micro/audit/entry_check city/micro/audit/entry_check
```

VERIFIED workflow: `prepare_cases.py KIND DATA` calls the original builders
with audit-owned output paths. `batch.py DATA [KIND ...]` prepares missing
job lists and calls `measure_runs.py` sequentially. Do not start a second batch.
Each simulation checks `free -m`, waits below 4,000 MB, uses one thread and
has a 1,190-second wall limit. No whole-city demand simulation is started.
Output XML is measured and fingerprinted, then deleted only after its small
checkpoint is flushed, renamed and the containing directory flushed. Restart
uses those completed checkpoints, refusing changed maps, routes or recorder
code. A partial preparation has no completed job list: move its audit-owned
partial directory aside before preparing it again. No source study is edited.
Actual sudden-power-loss durability remains UNKNOWN; tests simulate a flush
failure and verify reuse and stale-input refusal without a simulator.
Flushing asks the operating system to finish writing buffered data to disk.

VERIFIED final storage: `pack.py` builds the small kept evidence and moves
individual run checkpoints into `.work/checkpoints/`. To repeat a completed
audit, first run `python3 -B city/micro/audit/entry_check/pack.py --restore`,
then repeat the batch command. A restart during the batch uses the checkpoints
already in `evidence/` directly. Keep `.work/` for this reuse; its maps and
schedules are fingerprinted. `entrance_settings.py` records the actual XML
position/lane/speed instructions per entrance; `verify.py` checks the final
accounting, resource limits and original lane-count results without SUMO.
Reported-light local demand uses its original full network and needs
`measure_reported.py` to read compressed network lengths; it is still local
demand, not a whole-city trip simulation.

ASSUMED coverage ledger for this audit: three seeds for each retained main
case below, 432 valid run records in 144 cases. The six wrong-size short-link
trials are excluded. These are coverage counts, not a traffic acceptance rule.
Learned local supplements use day 16 and keep N and D separate. Earlier or
retired versions are assessed from kept evidence when exact rebuilding is
unavailable; their absence is explicit in the inventory and judgement table.

| Builder kind | Cases | Runs |
|---|---:|---:|
| pilot | 8 | 24 |
| lane_counts | 8 | 24 |
| short_links | 2 | 6 |
| sambuu | 2 | 6 |
| mapgap | 6 | 18 |
| repair (includes median same/joined/closed) | 33 | 99 |
| repair_shares (original diagnostic subsets) | 9 | 27 |
| split_road | 14 | 42 |
| enebish | 14 | 42 |
| variants | 9 | 27 |
| reported_lights (all four source families) | 16 | 48 |
| stands | 1 | 3 |
| lane_continuity | 22 | 66 |

These new trip-only runs measure insertion and road delay. Existing verdicts
are assessed using their retained original safety checks, not a new safety
certification from these runs. A diagnostic reproduces the source lift setting
only when that source used it; it is never adjusted to repair traffic.
VERIFIED recorder units: CSV teleport counts are warning events, not distinct
cars; collision counts are output records, not overlap durations. The compact
JSON uses the original recorder field names `lifts` and `collisions` for these
same counts. Published verdicts retain their original measurement units.
