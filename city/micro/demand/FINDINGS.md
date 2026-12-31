# Findings: does it matter where inside a zone a trip starts and ends?

> **Redone on 2026-12-31 with corrected speeds (map v25p, not accepted).** The first version let cars drive 100 km/h on roads without a
> speed tag. The rule is 60 (ASSUMED). The old numbers were 8,724-8,895 and 8,543-8,857 at the two watched junctions. Do not use them.

**In plain words.** A new map overloads two junctions. We asked whether our rule for choosing the start and end of each trip causes
that. Five reasonable rules, five random draws each, same 87,841 trips and same zone-to-zone table (a calibrated scenario, not a measured
number): Баянхошуу x Толгойт gets 6,936-7,122 cars and Алтай-3 gets 6,049-6,387. So the choice between these building-based rules
does NOT explain the load there. All 20 busiest junctions also passed. What remains: everybody takes the same quickest empty-road
route (these counts exaggerate for that reason), the zone table, or the map. None of the rules was chosen as "true".
The frozen map's rule (all ends on about 440 main-road pieces) was not one of the five and behaves very differently: see `../network/working_v2/README.md`.
At most junctions with few cars the choice does matter.

**Corrected speeds mattered more than any trip-end rule:** the watched junctions lost about 20 % and 28 % of their cars, and the busiest places moved
from one short stretch west of the centre to junctions across the centre.

## Checked with SUMO's own planner

The same 8,785 trips (every tenth) went through both planners (`planner_check.py`). Our route was never slower than SUMO's.

| SUMO's planner | same route as ours | difference at the 20 busiest and 2 watched junctions |
|---|---:|---|
| default: 1.5 s extra for each turn that must give way | 6,828 (78 %) | -4.7 to +12.5 % |
| without that extra | 8,455 (96 %) | 19 of 22 within 0.4 %; the others +1.1, +3.6 and +5.6 % |

So the two planners agree, and the 1.5 s extra explains nearly all of the gap. Nobody measured 1.5 s here: it is SUMO's default (ASSUMED).
It moves up to 12.5 % of the cars at single busy junctions, more than the trip-end rule does. **The simulations use it, this study does not.**
Both watched junctions barely react to it (-0.6 and +0.2 %).

The rest of this page is the detailed report, with its numbers brought up to date.

## Trip ends on v25p

**SOFTWARE TEST only.** No simulation, field validation, exam or acceptance of the map.

**VERIFIED from [junctions.csv](results/junctions.csv) and
[draws.csv](results/draws.csv)**. All 20 busiest SUMO junctions
passed the predeclared sensitivity test. Both junctions highlighted in
working_v2 passed too. The highest-ranked failure was 33rd
([all_used.csv.gz](results/all_used.csv.gz)). Counts are
sensitive in many other locations. No rule is selected by its junction loads.

**ASSUMED beforehand** in [PLAN.md](PLAN.md). Rank by mean
wanted cars across five rules and five paired seeds. Call a count robust if
the range across all 25 is at most 10% of that mean. This threshold is provisional.
It says nothing about capacity or which rule is true. Quickest empty-road
routes **exaggerate concentration** because drivers never divert from queues.
These are distinct cars wanting to cross each node during the departure cohort's
journeys, with no arrival-hour cutoff.

## What the review found

* **VERIFIED error in the submitted report**. Rounding means to 0.0 m
  hid four destination changes in comparisons that varied only the start.
  The first stricter run failed at footprint seed 101. In the old code a
  same-street trip always retried the destination. In the revised code
  the reference still retries the destination. Each alternative holds
  the reference choice on the unchanged side and retries only the other
  side. The old loop also rejected a successful twentieth retry.
* **VERIFIED access check gap**. The old crossing test used only the first
  passenger lane per street. The revised test compares all 104,983 external
  lane lines, including bus-only lanes. It also recognizes bridge-related
  parameter keys such as is_bridge. Eligible streets went from 79,333 to
  79,332 and eligible points from 992,649 to 992,632. No change was made
  to network capacity, route costs, or the pass rule.
* **VERIFIED evidence gap**. The original ID and time join did not test
  the zone labels against frozen streets. The new check follows the eight
  street connectors per side used by city/scripts/model.py build_graph
  with city/data/links.csv and zones.csv. All 87,841 labels match on both
  sides. For 29,350 trips at least one street serves more than one zone.
  The records support compatibility, without uniquely recovering every
  zone pair from the frozen roads alone.
* **VERIFIED evidence sources**. See [inputs.json](results/inputs.json),
  [checks.csv](results/checks.csv) and the before and
  after output below. The old seven tables reproduced byte for byte
  before repair. That reproduction did not catch the errors.
* **VERIFIED comparison of raw coordinates**. Across all 25 before/after
  draws, 9,894 start and 12,857 end coordinates differ. These are comparisons
  across code versions. Removing even one street can shift the cumulative
  probabilities used to sample other streets in the zone. The four erroneous
  destination changes were a separate comparison within the old version.
  Their distances ranged from 361.6 to 917.1 m. The total numbers passing
  and failing the robustness criterion were unchanged.

## What was built

VERIFIED files under [city/micro/demand](.). README.md audits
the old rule, gives evidence, explains terms and documents the inputs and
outputs. weights.py imports the original weight functions. streets.py reads
the map's lane shapes and passenger turns. study.py checks the frozen join, draws
positions and enforces the checks. audit.py checks connector membership,
ordered pair totals, unchanged sides and fallback locations. routing.py and paths.cpp find and verify
static routes. study.py and summarize.py produce the eight result files. review.py prints
the evidence behind the findings and compares raw draws. test_demand.py
covers the checks and published totals. .gitignore excludes scratch data and
the compiled helper. No inputs changed.

VERIFIED from bench/trips_100.rou.xml, v25p/trips.xml (the same trips as v24) and the completed
draws in checks.csv. All 87,841 IDs joined
once with identical seconds. Each corrected draw preserved every car's
ordered pair. All 22,500 pair totals matched, including 14,394 nonempty pairs.
The study expanded all 2,196,025 routes and checked 207,203,853 successive
street pairs against the original passenger turn graph. No failed
routes, prohibited street matches, drawn junction intrusions or changed zones
were found in the generated draws. The screen removed 54 otherwise eligible street pieces
at unconnected crossings and 472 candidate points within 2 m of a drawn
junction. None of 98,898 passenger street records has a bridge field.
**The physical no-bridge condition cannot be certified from these inputs.**

## Findings by junction

VERIFIED calculations from junctions.csv and draws.csv. The first range includes
all 25 counts. The second compares five rule means, averaging five seeds for
each rule. The last count column is the largest max-minus-min among the
five seeds for any single rule. The detailed CSV gives all individual draws.

| Rank | SUMO node | All draws | Rule means | Largest seed span | Total span / mean |
|---:|---|---:|---:|---:|---:|
| 1 | `cluster_4265853627_4265853628` | 10927–11141 | 10991.6–11103.4 | 147 | 1.94% |
| 2 | `cluster_1054352912_3911981611` | 9962–10740 | 10055.2–10586.0 | 234 | 7.48% |
| 3 | `cluster_2086224568_280742184` | 9327–9659 | 9419.0–9596.0 | 250 | 3.49% |
| 4 | `cluster_1055337678_1055337687_305119842_8047231656` | 8829–9188 | 8872.8–9137.6 | 123 | 3.97% |
| 5 | `cluster_5525610365_5525610369_5525610370_5525610374` | 8346–8726 | 8419.4–8687.6 | 147 | 4.45% |
| 6 | `cluster_2533599357_3279696277_4088707925_947444119` | 8209–8416 | 8260.0–8356.4 | 115 | 2.49% |
| 7 | `cluster_5525614585_5525614589_5525614594_8049360653` | 8033–8404 | 8110.8–8344.2 | 136 | 4.53% |
| 8 | `cluster_1054352981_1054353105_200777167_6518964489_#2more` | 7942–8374 | 8005.8–8318.2 | 169 | 5.28% |
| 9 | `cluster_13131463703_13830563348_2083723203_2083723205_#1more` | 8053–8193 | 8079.8–8149.6 | 92 | 1.72% |
| 10 | `cluster_318126753_804743254_804743279_804743361` | 7784–8028 | 7852.8–7944.6 | 160 | 3.08% |
| 11 | `cluster_1270396026_2513512815` | 7627–7889 | 7686.2–7833.8 | 194 | 3.38% |
| 12 | `cluster_1712421366_5472989220` | 7485–7794 | 7569.8–7700.2 | 217 | 4.05% |
| 13 | `cluster_1268520278_2499240117_8420542693` | 7332–7655 | 7378.6–7579.6 | 169 | 4.3% |
| 14 | `cluster_13131426177_2087847371` | 7308–7431 | 7377.0–7383.8 | 123 | 1.67% |
| 15 | `cluster_13131426197_14108944894_14108944895_14108971943_#5more` | 7232–7453 | 7290.2–7431.0 | 110 | 3.0% |
| 16 | `3913061711` | 7146–7520 | 7236.6–7417.8 | 181 | 5.08% |
| 17 | `cluster_13276245896_13276245897_14131069069_5541811327` | 7150–7436 | 7239.0–7376.8 | 160 | 3.93% |
| 18 | `200778676` | 7026–7343 | 7091.0–7305.6 | 153 | 4.4% |
| 19 | `cluster_2500456403_4205711089` | 7071–7323 | 7123.6–7230.2 | 228 | 3.51% |
| 20 | `cluster_305119856_3973275895` | 6870–7161 | 6912.8–7123.6 | 122 | 4.12% |
| 21 | `1477527671` | 6936–7122 | 6996.6–7054.8 | 136 | 2.65% |
| 59 | `cluster_13055593319_7983519700` | 6049–6387 | 6094.6–6338.0 | 112 | 5.45% |

VERIFIED from junctions.csv. A car can cross several of these nodes. My expectation
of some failures in the top 20 was wrong. The two watched nodes are now ranks 21 and 59.
Robust by this definition does not mean identical. At rank 2 the rule means differ by 531 cars,
more than the largest within-rule span of 234.

VERIFIED supplemental scan, same criterion, [all_used.csv.gz](results/all_used.csv.gz).
Of 38,274 nodes used at least once, 2,038 passed and 36,236 failed.
31,697 failures averaged fewer than 100 cars. Small denominators and
random variation matter. A failure cannot by itself establish a rule effect.
The first failures are rank 33, `6236425319`, spanning 6,308–6,984 (10.18%), and rank 58,
`cluster_1653176526_8049208694`, spanning 5,897–6,522 (10.05%). Zero-use nodes were left unclassified.

## Where the ends moved

VERIFIED from [movement.csv](results/movement.csv).
Each row below averages five per-draw statistics, rounded to whole numbers.
Street and square changes are the minimum numbers of ends to redistribute
to match the other counts. Distances are per-car straight lines. Per-street
and per-500 m-square counts for every draw are in results/streets.csv.gz and
results/squares.csv.gz. All comparisons have 87,841 ends on each side.

| Rule and side | Against | Street change | Square change | Median m | 95th percentile m |
|---|---|---:|---:|---:|---:|
| Reference start | supplied v24 | 38,533 | 5,724 | 652 | 1,390 |
| Reference end | supplied v24 | 34,560 | 4,492 | 560 | 1,209 |
| Footprint start | paired reference | 33,901 | 10,301 | 229 | 878 |
| Upper floors start | paired reference | 27,125 | 4,444 | 108 | 504 |
| Residential evidence start | paired reference | 45,375 | 23,900 | 347 | 1,197 |
| Equal places end | paired reference | 33,650 | 13,920 | 201 | 866 |

VERIFIED checks.csv and movement.csv. After repair, all 20 paired draws
agree exactly with the reference on the fixed street, position and coordinates.
For the six comparisons shown, redistribution by street exceeds redistribution
by square. The unaltered sides have zero in both columns.
The supplied comparison includes different random draws, street screens
and position sampling. It cannot isolate a change in weights.

VERIFIED from [inputs.json](results/inputs.json) and
ub_buildings.parquet. Of 415,996 buildings, 412,146 lack floors and 314,271
lack class. The residential evidence rule depends heavily on class
and subtype coverage. Restricting starts to residential evidence leaves 94,968 eligible
homes versus 382,305 with the inclusive assumptions. It places 558 starts
by centre fallback across two zones. In zone 20 all 479 starts share one point.
Other home rules require 79 fallback starts. Destinations need 265 fallback
ends in five zones for the reference and 731 in 15 zones for places alone.
No trip was removed.

VERIFIED floor check on eligible buildings with recorded heights in floors
(command below). The small dwelling, apartment and other small building
medians are 1, 9 and 1 floors, matching the old defaults. The 913 other
large buildings have a median of 3 floors, below the old guess of 5.
The recorded subset cannot establish occupancy or the heights of the
11,853 other large eligible buildings missing floors.

## Limits and corrections to the brief

* VERIFIED bench starts use 448 directed pieces and ends 439. The frozen file
  lacks zone labels. The generator was unnecessary. We relied on the recorded
  v24 labels checked by ID, time and connector membership. The original hidden pair assignment cannot
  be independently established from the frozen routes alone.
* VERIFIED ../network/streets/trip_ends.py relative to the demand folder
  spreads over nearby street length with fallback. The study has no
  observed building entrances. Trips do not literally start at building points.
  ASSUMED use the old weights on a common screened street set. This isolates
  weight changes. Neither direct service access nor the true spread radius
  can be inferred. The conclusions are conditional on that common screen.
* MAPPED OSM locations, road labels and places are proxies. VERIFIED the
  street converter merges service with residential and the supplied network
  lacks complete bridge tags. ASSUMED conservative exclusions include local
  class and speed limits, name and tag checks, geometric crossing exclusions
  and clearance from all drawn junctions. A complete no-bridge guarantee
  remains **unverified**, particularly over water. No physical access claim.
* ASSUMED missing use ranges from excluded to included for eligible homes.
  Missing floor cases use footprint alone, existing guesses or upper-quartile
  recorded counts. Place-only destinations remove work building dependence.
  These are scenarios, not estimates of statistical confidence. There is no
  evidence here to choose a unique rule. Retain the spread for review.
  The prior queue observations in working_v2 do not establish which
  assignment is valid or whether an actual junction is overloaded.

