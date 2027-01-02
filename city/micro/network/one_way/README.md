# Zaisan south-area SOFTWARE TEST

> **OUTDATED RULE, 2 January 2027.** The owner, who lives there, says that the one-way ring of 2023 was temporary: the east and north sides are two-way today, one lane each way; the sharp left turn at the bridge is illegal.
> Everything below that uses the one-way or widened ring is kept as history and must not be used for a map. Current work: `../ring_rules/`.

No car-by-car simulation here has passed an exam. VERIFIED means an executed check
or named file supports the number. MAPPED means OpenStreetMap; REPORTED means the
supplied road report or chief's finding; ASSUMED means a modelling choice.
Unknown causes and street conditions remain UNKNOWN.

**Later findings of the chief engineer are in `LOCKUPS.md`: the cause of the rare lock-ups, the fault at crossing 13912743044 and `join_pair.py`.**
In 100 further mornings `wide` did lock up once, so "20 of 20 drained" below does not mean "never". `REPORT.md` and `AUDIT.md` are the developer's own reports; the chief engineer repeated three mornings (before 7201, wide 7201 and 7210) and got the same numbers.

## Current command

From the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python3 city/micro/network/one_way/south_area.py
```

TASK3 cancels all further large-area 100% runs and waiting for the earlier frozen
routes. The supplied south maps and all 3,738 planned visits are copied unchanged
from `work/one_way/chief/south`. Its PLAN.md predates the first experiment.
The north boundary is 200 m north of bridge centre. No proposed-street run is made.

ASSUMED boundary: northbound cars can leave without a downstream city queue;
southbound arrivals use fixed external free-driving times. This cannot predict
queues returning over the bridge or real journeys into the city. Whole intersecting
edges are retained, not geometrically clipped stubs. Re-entry visits are separate;
the ledger preserves their source car ids, but their outside dependency is absent.

The runner moves removed ends to legal streets, then projects old lane-0 points
onto reshaped retained lanes. ASSUMED: lane 0 is the reference line. Numeric end
positions retain their physical location as closely as the new geometry permits.
Every id and scheduled departure remains; no visit is removed. Projection ledgers
and input hashes are in `work/one_way/south`.

Ten learning mornings per map use seed 42, daily seeds 42001..42010. The experienced
morning-10 routes are frozen. Evaluation uses 20 paired seeds 7201..7220, replacing
the supplied plan's five seeds. Drivers learn routes with the existing project
learner's settings; ten mornings are not proof of convergence. The end is the
larger of 5399 s and last scheduled entry plus 1800 s. It is identical for both maps.

The prewritten gate is ASSUMED: at least 95% of cars due before 09:00 must finish.
This is a software-use gate, not a traffic exam or proof that the map is correct.
All-finished counts are reported separately. Results can differ from the chief's
initial 45/45 wide and 0/5 before because projection and seed sets differ.

## Records, resource limits and restart

Learning and evaluation both retain compact per-car records: entered, waiting to
enter, active, arrived, consecutive 300-second stand, later recovery, planned route,
observed route, travel time and separate departDelay/timeLoss. Unfinished travel
is a lower bound. Bridge counters count observed use of each directed bridge edge;
they must not be read as guaranteed end-to-end crossings for unfinished cars.
Minute queues include zero observations. Cars never entering retain planned routes.

TASK3 needs standstill diagnosis during learning, so minimal id, speed, lane and
x/y trajectories are now collected there too. These diagnose software lock-ups;
they are not observations of real drivers. The threshold below 0.1 m/s is ASSUMED.

One simulator/heavy job runs at a time, with one thread and a 1200 wall-second
simulator limit. The memory gate waits below 4000 MB available. Teleports are
disabled equally; collisions remain warnings and are counted. No impatience,
capacity, departure or jam setting is adjusted to obtain better flow.

Finished records and the learner checkpoint save immediately. The final tool
archives its last trajectory frame internally; no background helper is required. Repeating the same
command resumes; changed map, demand or measuring code refuses stale inputs.
Completed archives can be re-summarized without re-simulation. For a fresh study,
use `--out /home/lane/work/one_way/work/one_way/south_new`. Partial checkpoints
require their original code version; the executed version for this study is
archived under `south/source_used`. Only generated redundant traces/raw files are removed. Big outputs are ignored
under `work/one_way`; kept evidence must remain below 2 MB.

## Lock-up and collision evidence

`south_diagnostics.py` records continuous stop times and space-blocking candidates.
`south_report.py` also examines saved final snapshots: a car may be held by a close
leader, occupied downstream path/exit, or a priority foe. An 8 m leader spacing, 13 m downstream clearance, 10 m approach stop-line
threshold and 5 m vehicle body are ASSUMED. Internal paths are examined even
when the stopped front is farther from their end. Strongly connected candidate groups are
possible circles of mutual waiting, not verified SUMO blocker queries. The simple
stop-onset diagnostic has up to one second uncertainty after a moving sample.
Missing snapshots or missing dependency edges do not prove absence of deadlock.

`south_plot.py` draws the saved wait-circle example using assumed body sizes.
`south_geometry.py` lists collisions by place for the 20 evaluated mornings per
map. It tests whether the lane geometry already exists in before, and whether a
nearby inherited lane overlaps it in parallel. Such overlap is a drawing-fault
candidate; actual victim lane and causal priority cannot be inferred solely from
a collision coordinate. These uncertainties remain explicit. No repair is made.

The large-area all-demand run is preserved as a null result: both maps jam, with
unverified assumed lights north of the bridge. It cannot identify a ring effect.
Only completed large-area 30% runs are retained; no further such runs are started.
The 100% inputs have building ends (experimental); 30% learned D inputs have
main-road ends. Their results do not isolate a demand-scaling effect.

## Final reusable tools

- `south_area.py`: current one-command preparation, learning, evaluation and summary.
- `south_diagnostics.py`, `south_report.py`, `south_geometry.py`: evidence and analysis.
- `make_one_way.py`: deletion-only ring patch; `osm` refuses; widening uses the supplied tool.
- `widen_ring.py`: chief-supplied drawing, unchanged. `check_wide.py` is its pytest review.
- `move_ends.py`: removed ring/stub ends, same ids/departures, displacement ledger.
- `cut_area.py`: reusable whole-edge rectangle extraction and complete visit ledger.
- `split_road.py`: two-way split, plain priority node and reusable trip/route remapping.
- `variant.py`, `map_tools.py`: generic local-street drawing and exact cut-to-full graft.
- `measure.py`, `common.py`: per-car/queue accounting and bounded serial file/process helpers.
- `inventory.py`, `check_patch.py`: OSM rule inventory, byte/graph checks and small-car helper.

The proposal geometry picture and earlier split/byte proofs remain historical
artifacts. No traffic comparison with that proposed street was run. Its initial
nominal-length override was corrected in the builder; no further proposed-street
simulation is authorized by TASK3. One-off task2 build/finalization/run scripts
were removed after their useful functions moved into map_tools.py.

The independent review is in `AUDIT.md`, with one row for every brief point.
A graft copies changed map elements into a larger map while preserving other
text exactly. It now refuses missing edits, duplicate keys and coordinate changes.
Single-car caches require matching map, movement and output checksums (file
fingerprints); unsigned historical files refuse reuse. Preparation stages its
copies and projection before publishing them. The report recomputes saved
totals from each car and verifies queues, collisions, seeds and frozen routes.
The inventory has 370 rows, of which 332 obedience answers remain UNKNOWN.
The split helper accepts numeric end positions and inline routes; symbolic
random positions and references to separately named routes refuse safely.
Inline means each car contains its own list of streets. A strongly connected
group of roads lets a car reach every road in that group from every other one.

Static audit rebuild, using a fresh output folder each time:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python3 city/micro/network/one_way/map_tools.py --audit-dir work/one_way/audit_new
```

This verifies the historical full-map hashes and writes corrected proposal
geometry without running vehicles. The audit's corrected copies are in
`work/one_way/audit`; their usable lengths exclude junction space. Historical
proposal single-car results apply only to the historical maps.

```sh
python3 -m pytest -q -p no:cacheprovider city/micro/network/one_way
python3 city/micro/network/one_way/south_report.py
python3 city/micro/network/one_way/south_geometry.py
```

The last two commands analyze existing outputs only; pass the same `--out` when
using an alternate study folder. `REPORT.md` gives actual
commands/results, limitations and the review findings. Source maps remain read only;
.git is read only by project instruction and the runner owns the local commit.

VERIFIED completed evaluation: before drained 6/20, wide 20/20. The 95% gate
passed 14/20 and 20/20. Wide 7210 had 578 recovered five-minute stops and 78
collisions. No clean simulation or real-traffic conclusion follows. Full tables
are in evidence/south_runs.csv and south_collision_places.json.
