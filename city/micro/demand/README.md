# Where within a zone could trips begin and end?

Offline SOFTWARE TEST only. The results use v25p: v24 with speeds corrected, same trips, same streets.
Where this page says v24, the streets are identical. To repeat it, put the v25p map in the v24 place of DATA. The map is unaccepted. No simulation or exam here.
[PLAN.md](PLAN.md) gives the expectations and the pass rule. See
[FINDINGS.md](FINDINGS.md) for findings. No choice depends on relieving congestion.

**Evidence key for this folder**. VERIFIED means file contents or calculations
that can be checked against the named inputs. MAPPED means OpenStreetMap (OSM)
data, with no field check. ASSUMED means a modelling or comparison choice.
No REPORTED city totals were used. The outputs are VERIFIED calculations under
ASSUMED rules on these inputs. They cannot verify actual travel.

## Reproduce from here

Set DATA to the supplied read-only data root containing bench, v24,
ub_buildings.parquet and places.json. Use Python 3.13, NumPy, SciPy, PyProj,
Shapely, PyArrow, sumolib and a C++20 compiler. Keep one thread. Use a fresh subfolder
under scratch for the uncommitted data. The separate local review Git
directory also lives under scratch and must be kept if using that branch.
Reproduction leaves the checked-in tables alone.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/pylib
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
g++ -std=c++20 -Wall -Wextra -O3 -shared -fPIC paths.cpp -o paths.so
timeout 1150 python3 -u study.py "$DATA" scratch/reproduction
timeout 180 python3 summarize.py scratch/reproduction scratch/reproduction/tables
diff -qr results scratch/reproduction/tables
python3 review.py
python3 -m pytest -q -p no:cacheprovider test_demand.py
```

## What the existing rule actually assumes

VERIFIED against ../network/streets/trip_ends.py unless noted. The constants,
interpretations and choices below are ASSUMED. The files support the inputs,
not the probabilities of making trips.

* The frozen vehicle number is taken as a draw index. The old script recreates
  a zone table from the city model, settings entry 5, empty-road costs and seed
  20260101. It samples ordered pairs with replacement, dropping negative
  weights, and requires both road pieces to belong to the respective connector
  sets. A connector is an imagined link between a zone centre and one
  of eight nearby street starts or finishes. It can serve more than one zone.
  VERIFIED city/scripts/model.py (build_graph, prepare, make_od) and
  city/data/settings.json. The ASSUMED connector speed is 20 km/h.
  The model scales speeds inside and outside 3 km from its centre and adds
  signal time. It discounts population with distance, weights homes and work
  by direction from the centre, combines attraction and population shares
  75/25, discounts longer journeys, excludes same-zone pairs, and balances
  rows and columns 40 times. It mixes that result 75/25 with reverse trips
  where reachable. Treating every start as home therefore oversimplifies
  even the old model. This study has no observed purpose for individual trips.
  The supplied bench routes themselves give IDs, times and street sequences,
  without zone labels. This study instead uses fromTaz and toTaz in v24/trips.xml
  (the recorded zone numbers), joined one-to-one to bench/trips_100.rou.xml
  by ID and checked for exact departure equality. audit.py verifies both
  street memberships for each pair using city/data/links.csv and zones.csv.
  It repeats the connector distance calculation (111.2 km per degree north,
  74.7 east), without drawing a new trip table. Some street memberships
  overlap, so the labels are compatible evidence with remaining uncertainty.
  This comparison never rescales trips by population or attraction.
* Every start is treated as a home, every arrival as a morning destination.
  The old script copies departures unchanged. VERIFIED from the frozen routes
  and results/inputs.json, seconds 0–3599 contain 14,846, 14,762, 14,627,
  14,480, 14,523 and 14,603 trips in successive ten-minute intervals. Roughly
  even timing is visible. A uniform generator, real peak shape, trip purpose,
  return trips, household links and correlations with departure time are unknown.
* VERIFIED input columns in ub_buildings.parquet give points, footprint area,
  broad subtype, finer class and occasionally floors. Provenance and completeness
  of individual records are unknown. For homes require at least 15 m² and
  subtype residential or missing. Exclude garage, garages, industrial, commercial,
  retail, school, kindergarten, hospital, university, greenhouse, barn, roof,
  shed, warehouse, office and kiosk classes. Other uses can slip through.
  Draw in proportion to footprint times floors, implicitly equal trip rates per
  m². Fill missing floors with one for house, ger, detached, hut or cabin,
  nine for apartments, otherwise one below 300 m² and five from 300 m².
  A ger is a traditional round dwelling. Area alone cannot identify one.
* Work weight is footprint times floors (one when missing), multiplied by
  1 for commercial, retail, education, medical or civic subtype, 0.3 for
  industrial, entertainment or transportation, 0.1 for religious and zero
  otherwise. Missing subtype contributes no work weight.
* MAPPED places.json (OSM base 2026-12-30) supplies tags and points or centres.
  Use the first present tag key in order amenity, shop, office, even if its
  value has zero weight. Amenity weights in equivalent m² are university
  and marketplace 5000, college and hospital 3000, school 2000, townhall
  1000, kindergarten and clinic 600, bank 300, others zero. Mall 5000,
  supermarket 800, other shops 100 and offices 500. Sum with work buildings.
  Unlocated places are ignored. Duplicate sites, occupancy, opening hours
  and actual visits are unknown. A place inside a work building may count twice.
* MAPPED road classes and shapes are converted into the SUMO network.
  VERIFIED ../network/working_v2/README.md documents assumed lane counts,
  speeds, street joins and restrictions. The old script keeps passenger
  streets with usable lane turns in the largest mutually reachable group.
  It allows pieces at least 5 m long except types containing motorway, trunk
  or _link. There is no general bridge or junction footprint check.
* Each point belongs to its nearest centre from ../../data/zones.csv using
  straight-line distance in map metres. Both directions can count as separate
  streets. Old street samples include segment endpoints at roughly 10 m
  spacing. Each represents equal length within its segment. Positions are
  clamped 0.1 m from the ends and rounded to tenths, so sampling coordinates
  can differ from final positions. Divide weight among same-zone samples
  within 150 m by represented length. This ignores fences, entrances, slopes,
  crossings and walking access. With none, try only the closest 40 samples
  within 200 m for the nearest in-zone one, else lose that source weight.
  Renormalize within the zone. With no support use a sample nearest the
  centre in-zone, or anywhere if the zone has none.
* The old draw samples starts and ends independently with replacement by zone,
  using seed 20260102. Retry the end up to 20 times on the same directed
  street and report remaining coincidences. SUMO chooses the best departure
  lane, with speed zero on residential, living_street, unclassified, service
  or road, otherwise maximum. These choices do not establish a real entrance
  or a safe merge. The old movement diagnostic uses the middle shape vertex
  on the benchmark, which can be far from half the street length.

## What changes here

ASSUMED common access screen in streets.py. Only single-lane local streets
of the five classes above, at most 8.34 m/s (about 30 km/h), at least 10 m
long and in the largest mutually reachable passenger group. This is a
conservative proxy for direct access. VERIFIED local_streets.for_netconvert
in ../network/streets relabels service as residential and can also slow
unpaved streets. A separate service-road comparison is unsupported.

Reject internal edges, ramp IDs or tags, links, bridge or tunnel indicators
including names, and both streets at a geometric crossing without a common
junction. Compare all ordinary lane centrelines, even bus-only lanes.
This detects possible height differences. It misses crossings not drawn in
the network and ignores crossings between streets with a shared endpoint. Split each street into equal lengths of at most 10 m. Use each
midpoint on the single lane, outside every drawn junction by more than 2 m.
If a junction has no shape, use its point as a precaution. VERIFIED
results/inputs.json records zero missing shapes on v24. Shapes and distances
refer to v24/working.net.xml.gz. None of its passenger streets has an edge
attribute or parameter key containing “bridge”. A crossing might be
unrelated to a bridge. An unnamed bridge over water might have no crossing.
**Physical bridge absence remains unknown.** No field verification is implied.

ASSUMED use the same 150 m spread, then search all in-zone points up to
200 m. With no supported weight use the in-zone point nearest the centre.
Stop if none exists. No trips are dropped. Draw with matching random numbers
by car, side and seed across rules, preserving row order and departures.
If both ends land on one directed street, the reference retries the destination.
For alternatives, copy the reference draw on the unchanged side, including
any retries, then retry only the experimental side if needed. Fail after
20 unsuccessful redraws. Test final zones by coordinate for each car and
compare every pair total. Repeat every draw.

ASSUMED rules in weights.py, one change at a time. The reference shares
the access screen. It is a controlled comparison with the old weights.
The supplied v24 draw is also kept for geographic comparison.

| Rule | Start weight | End weight |
|---|---|---|
| reference | existing home rule | existing work plus places |
| footprint | eligible area alone, a single-storey proxy | unchanged |
| upper | recorded floors where available, otherwise group upper quartile | unchanged |
| residential | existing home rule only with residential subtype or residential, apartment or small dwelling class | unchanged |
| places | unchanged | one per located place with positive existing draw, no work buildings |

VERIFIED results/inputs.json from the building file. Of 415,996 buildings,
314,271 lack class, 314,040 lack subtype, 412,146 lack floors and 312,827 lack
both class and floors. No missing entries were edited. The residential rule
ranges down to zero home weight for unknown use. The inclusive cases admit
unknowns subject to the old exclusions. The upper quartile is the recorded
value at or immediately above the 75th percentile for eligible homes.

| Group | Recorded | Missing | Recorded median | Old default | Upper case |
|---|---:|---:|---:|---:|---:|
| House, ger, detached, hut or cabin | 412 | 90,565 | 1 | 1 | 2 |
| Apartments | 1,495 | 2,041 | 9 | 9 | 12 |
| Other below 300 m² | 611 | 274,415 | 1 | 1 | 2 |
| Other from 300 m² | 913 | 11,853 | 3 | 5 | 6 |

VERIFIED recorded medians from the building file using the eligible groups
above (command in the lane report, not kept). Three old defaults match the middle recorded
value. For other large buildings five floors exceeds the median by two.
The first two columns count buildings, the last three give floors.

ASSUMED these are sensitivity cases. They do not bound all possible uses or
heights. Missing floors may be systematically different. The places case
tests removing reliance on work building data and changing relative place
weights together. Unknown businesses missing from both sources remain unknown.

## How to read the routes and outputs

ASSUMED quickest empty-road times use street length divided by fastest
passenger speed, plus the shortest permitted internal lane chain for that
turn. An internal lane connects streets inside a junction. Time is rounded
per turn to microseconds. Using the full start street and omitting the last
adds a constant for fixed ends, so it leaves the fastest choice unchanged.
Changing lanes within a street is assumed possible. No waiting, congestion,
light penalties or route learning. **This exaggerates concentration on fast
corridors** because a queue never discourages the next car. These paths
can differ from the converted map's cleaned routes. They prove connectivity
under this cost model only.

VERIFIED implementation in streets.py, paths.cpp and routing.py. Each directed
street is a vertex in a graph. Each allowed turn is a link. The search removes
streets in order of estimated cost to remove them, storing shortcuts for paths
that could otherwise be lost. The limit on looking for alternative shortcuts
can leave extra links. It never truncates route queries. Searches from both
ends meet at the least combined time. Expand every shortcut and check every
turn and endpoint against the original graph. Compare one route per batch
with SciPy's independent shortest path calculation. Equal times keep the
first meeting in street index order. A path with the same cost may use
different streets. The checks cover the specified graph. Real turns remain
unknown. Count each car once per junction crossed,
excluding the downstream junction of its final street. A junction here is one
SUMO node, so nearby nodes may describe the same corridor.

VERIFIED outputs from study.py and summarize.py under PLAN.md. All refers to
the reference plus four alternatives, five seeds each. Text tables ending
in .gz are compressed CSV files, readable with gzip.

* results/checks.csv has one row per completed draw. repeated_trips counts
  choices reproduced from the same seed. screened_ends counts both sides
  checked against the eligible point set. nonempty_pairs counts occupied
  cells after comparing all 150 × 150 ordered pair totals. unchanged_ends
  counts positions compared exactly with the paired reference on the side
  with unchanged weights (zero for the reference itself). Fallback starts
  and ends are checked for concentration on one point per side per zone.
  routes counts expanded paths, turns counts checked transitions along
  those paths, and scipy_comparisons counts independent time checks.
* results/inputs.json gives coverage. multiple_connectors counts trips
  where at least one frozen street belongs to more than one zone's set.
  crossing_exclusions counts otherwise eligible streets removed for
  unconnected crossings, before screening positions near junctions.
  Lost fractions and fallback rows use columns 0–5 for reference, footprint, upper and residential starts, then
  reference and places ends. Loss is source weight without a nearby point
  before normalization. Fallback rows give zone, column and number of trips.
* results/streets.csv.gz and squares.csv.gz count each side separately.
  The supplied draw and all 25 new draws share the same rows, omitting
  only all-zero rows. A street is one directed piece. Grid labels are the
  lower left corner in v24 local metres east and north from its origin.
  A point on a grid line belongs to the square east or north of the line.
* results/movement.csv gives occupied bins, peak counts and half the sum
  of absolute count changes (minimum ends to redistribute). moved_points
  counts actual changes in coordinates before rounding. The table also gives
  straight-line displacement per car summarized by mean, median and p95
  (95th percentile). The supplied draw uses the first passenger lane as a
  position proxy. It has different safeguards and random numbers. Use
  against=reference to isolate weight changes with paired seeds. Distances
  depend on the pairing and do not measure real household relocation.
* results/junctions.csv gives rank, location, range across 25 counts, range
  of five-draw means and largest within-rule range for the top 20 and both
  watched nodes. results/draws.csv gives all five counts and their range
  for each rule at each of those nodes. results/all_used.csv.gz extends the
  summary with individual rule means to all nodes with at least one car.
  A PASS tests the relative range only. A FAIL can arise from random
  variation alone, especially with small counts.
* scratch holds uncommitted NumPy arrays. In v24 trip order, ids indexes the
  street list in base.npz, pos gives metres along the street and points gives
  local coordinates. The two columns are start and end. counts indexes the
  junction list. No simulation inputs are replaced.

## Review utilities

VERIFIED source code. review.py prints figures for the report. Its optional
`--compare BEFORE AFTER` reads the raw NumPy draws produced by two study
runs, in the same car order. It measures coordinate changes before rounding.
The report records the old and corrected results. probes.py repeats the
separate route checks using graph queries and a small input for duarouter
(the SUMO route planner). The commands are in the lane report, not kept. The probes do
not choose weights or contribute to junction counts.
