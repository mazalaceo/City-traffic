# Approved-area redraw: both lane drawings rejected

> **Chief engineer's summary (1 January 2027). Closed; no further rounds.** Our map probably has four lanes each way on part of Чингэлтэйн өргөн чөлөө where the city's text says four in all. Six rounds did not give a drawing without collisions: "two" 1 and "flare" 2 collisions, each in 10 runs with building trips, where the old map has none (limit: none, fixed beforehand). The fault stays in the map and is listed as a known fault.
>
> **The delay figures of this cut-out must not be read as traffic.** The redraw with unchanged lanes seems to cut the mean delay from 196 to 63 s. I split it for one run (main-road trips, seed 42016, `departDelay` and `timeLoss` in the trip file): delay on the road is 54.2 s on both maps; waiting to *enter* the cut-out falls from 149 to 12 s. Nearly all of that is one entrance, `1447107709#1`, 17 m long: 348 cars wait 1,122 s on average on the old cut-out and 20 s on the redraw, where that road is cut in two pieces. In the whole city cars drive onto this road and do not start there. The delays of rounds 1-5 ("134 to about 180 s with fewer lanes") contain the same fault and are withdrawn. The verdict rests on collisions only, so it does not change.
> Rule for later cut-outs: always report "waiting to enter" and "delay on the road" separately, and start cars far enough outside.

The 21-junction redraw control passes the structural and collision gates. Both
lane-change drawings fail: two has one northern-crossing collision; flare has
one there and one at fork 13131426183. Keep v25p and its documented lane fault.
No v25l is released. These are SOFTWARE TESTS, not measured city traffic; no
simulation has passed an exam. The lane arrangement at crossings is ASSUMED.
The city quotation of 29 August 2024 says four lanes total (the chief engineer read
the same text; nobody confirmed it on the street). Ногоон нуурын гудамж keeps its lane count; neighbouring geometry is
included only where the approved crossing redraw requires it.

The area is exactly round6_area.csv: 21 existing crossings, no added neighbours.
There are 22 interpolated middle cuts and 21 short roads cut at their outer end.
Only the inner side is blended over 5 m when needed; outside stop lines stay put.
Plain XML retains old centre/lane lines, side placement, widths, custom outlines,
stored lengths, permissions and speeds as input. Netconvert draws all inner
roads and crossings together. Stored simulation lengths can differ from drawn
arc lengths. Source request tables are restored only after explicit edge-pair
prohibitions cannot reproduce selective lane responses. New merge rules remain
converter-enforced. Active light programmes and whole-map programme text stay
unchanged. Six exported signal-off defaults differ in the lane variants; off
mode was not tested, and neither variant is released.

MAPPED means a map claim; VERIFIED means the named check/source supports it;
REPORTED means a public statement; ASSUMED means our choice. Unknown stays unknown.
The accepted physical street questions remain in evidence/questions_short.csv.
HISTORY.md contains earlier rounds. Their code and diagnostic snapshots are in
old_method/. Fifty INVALID N records preserve two position-mapping mistakes;
the final 80-run grid uses corrected routes, checked against actual cut lengths.

To reproduce from the project root, run these scripts in order with
`PYTHONPATH=/opt/pylib python3 city/micro/network/lane_counts/NAME.py`:
`local_redraw`, `local_checks`, `local_runs`, `local_positions`,
`local_candidates`, `local_admit`, `local_tiny`, `local_proof`, `local_compare`,
`local_finish`, `local_review`, `local_verify`, `local_boundary`. Saved runs resume only when their
input/code hashes match. One simulation runs at a time; low memory waits for
4,000 MB; each run has a 20-minute limit. No trips are dropped or demand fitted.
The handover command refuses because neither drawing passes every seed group.

Read local_summary.csv for five-seed delay/stuck spreads and local_queues.csv
for every approach, including zero queues. Queues are stopped cars sampled each
second; stuck means 300 consecutive halted samples. Cut halves and the flare
piece are counted together under the original road name. local_collisions.csv
lists every event and planned streams; actual lane choice remains UNKNOWN.
local_91_movements.csv proves all old movements: 85 rebuilt, six outside unchanged.
The compressed clearance tables compare every interacting pair, waiting distance,
angle, body clearance and protrusion; each regression names changed lane inputs.
Outside feedback, other mornings/seeds and current street conditions are UNKNOWN.

Tests start no simulators and impose no memory/process-idle gate:
```sh
PYTHONPATH=/opt/pylib python3 -m pytest -q -o cache_dir=city/micro/network/lane_counts/work/pytest_cache city/micro/network/lane_counts
```
Evidence uses gzip for larger tables. Supplied files and .git stay read only.
