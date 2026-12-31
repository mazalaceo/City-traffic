# Findings: does it matter where inside a zone a trip starts and ends?

> **WARNING, 2026-12-31: made with wrong speeds.** Roads without a speed tag were driven at 100 km/h (tertiary roads 80), the map converter's
> default, instead of the city model's written rule of 60. With the rule applied, 45,363 of 87,841 trips take another route
> (new map, one draw, empty-road routes). Do not use the numbers below until they have been redone. See `../handoff/CHECKPOINT.md`, section 11.
>
> First recount, same trips and ends (one draw): Баянхошуу x Толгойт 8,661 -> 6,938, Алтай-3 8,471 -> 6,144, and the road through
> `12236641332` 12,715 -> 1,628. That the choice of trip-end rule hardly matters was also found with the wrong speeds, and must be tested again.

**In plain words.** The new map (v24, not accepted) overloads two junctions. We asked whether our rule for choosing the start and end of
each trip causes that. Five reasonable rules, five random draws each, same 87,841 trips and same zone-to-zone table (a calibrated
scenario, not a measured number): the two junctions still get 8,724-8,895 (Баянхошуу x Толгойт) and 8,543-8,857 (Алтай-3) cars.
So the choice between these building-based rules does NOT explain the overload. What remains: everybody takes the same quickest
empty-road route (these counts exaggerate for that reason), the zone table, or the map. The rules stay as they are; none was chosen.
The frozen map's rule (all ends on about 440 main-road pieces) was not one of the five, and behaved differently in simulation.
At most junctions with few cars the choice does matter.

**Checked in review.** The study was rerun: all eight result files identical, 17 tests pass. Two draws were also routed with SUMO's own
planner. Cars wanting each junction, planner against this study:

| Junction | reference, seed 42 | difference |
|---|---|---|
| Баянхошуу x Толгойт `1477527671` | 8,661 / 8,747 | -1 % |
| Алтай-3 `cluster_13055593319_7983519700` | 8,471 / 8,579 | -1 % |
| `456720805` | 13,936 / 13,594 | +3 % |
| `12236641332` | 12,715 / 12,352 | +3 % |
| `10290795597` | 5,893 / 5,615 | +5 % |

The second draw (footprint rule, seed 42) gave the same picture: -1 % at the first two, +3 to +5 % at the others.

The rest of this page is the lane's own report.

## Trip ends on v24

**SOFTWARE TEST only.** No simulation, field validation, exam or acceptance of v24.

**VERIFIED from [junctions.csv](results/junctions.csv) and
[draws.csv](results/draws.csv)**. All 20 busiest SUMO junctions
passed the predeclared sensitivity test. Both junctions highlighted in
working_v2 passed too. The highest-ranked failure was 73rd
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
v24 lane shapes and passenger turns. study.py checks the frozen join, draws
positions and enforces the checks. audit.py checks connector membership,
ordered pair totals, unchanged sides and fallback locations. routing.py and paths.cpp find and verify
static routes. study.py and summarize.py produce the eight result files. review.py prints
the evidence behind the findings and compares raw draws. test_demand.py
covers the checks and published totals. .gitignore excludes scratch data and
the compiled helper. No inputs changed.

VERIFIED from bench/trips_100.rou.xml, v24/trips.xml and the completed
draws in checks.csv. All 87,841 IDs joined
once with identical seconds. Each corrected draw preserved every car's
ordered pair. All 22,500 pair totals matched, including 14,394 nonempty pairs.
The study expanded all 2,196,025 routes and checked 211,660,751 successive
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
| 1 | `456720805` | 13503–13832 | 13579.6–13788.6 | 165 | 2.41% |
| 2 | `cluster_456720803_947443903` | 13113–13426 | 13139.8–13367.2 | 122 | 2.37% |
| 3 | `5119427552` | 12370–12719 | 12393.8–12672.8 | 128 | 2.79% |
| 4 | `10701136736` | 12325–12660 | 12349.2–12607.0 | 120 | 2.69% |
| 5 | `10701158379` | 12298–12642 | 12323.4–12584.4 | 127 | 2.76% |
| 6 | `12236641332` | 12249–12602 | 12296.6–12543.0 | 145 | 2.85% |
| 7 | `1882685655` | 12215–12519 | 12257.2–12478.0 | 155 | 2.46% |
| 8 | `9869155946` | 12210–12549 | 12247.6–12480.2 | 157 | 2.74% |
| 9 | `5119431425` | 12182–12515 | 12226.8–12441.2 | 152 | 2.7% |
| 10 | `10701136748` | 12184–12487 | 12223.0–12429.0 | 149 | 2.46% |
| 11 | `3104984882` | 12156–12459 | 12197.0–12403.8 | 146 | 2.46% |
| 12 | `11434300975` | 12091–12370 | 12130.0–12328.2 | 151 | 2.28% |
| 13 | `2442338351` | 12037–12352 | 12103.4–12302.8 | 148 | 2.58% |
| 14 | `6540812310` | 12030–12340 | 12079.4–12278.6 | 164 | 2.54% |
| 15 | `6540812317` | 12022–12324 | 12069.8–12269.4 | 151 | 2.48% |
| 16 | `13852084725` | 12017–12317 | 12064.8–12264.2 | 150 | 2.46% |
| 17 | `1882685818` | 12014–12302 | 12059.8–12254.4 | 156 | 2.37% |
| 18 | `4516510968` | 12009–12307 | 12056.2–12250.4 | 150 | 2.45% |
| 19 | `2498139780` | 11971–12282 | 12033.0–12234.0 | 146 | 2.56% |
| 20 | `2498151050` | 11960–12263 | 12019.6–12214.4 | 151 | 2.5% |
| 46 | `1477527671` | 8724–8895 | 8755.4–8843.6 | 98 | 1.95% |
| 48 | `cluster_13055593319_7983519700` | 8543–8857 | 8564.4–8839.2 | 76 | 3.62% |

VERIFIED from junctions.csv. Ranks 1–20 lie between longitudes 106.87628
and 106.890869, along a short corridor. A car can cross several of these
nodes. My expectation of some failures in the top 20 was wrong. The two
watched nodes (46 and 48) still attract thousands of cars in all cases.
At rank 48 the footprint mean is 8,839.2 against the reference's 8,564.4.
That 274.8-car shift exceeds the largest within-rule span of 76 even though
the count passes. Robust by this definition does not mean identical.

VERIFIED supplemental scan after seeing the corridor, same criterion,
[all_used.csv.gz](results/all_used.csv.gz).
Of 38,260 nodes used at least once, 2,097 passed and 36,163 failed.
31,670 failures averaged fewer than 100 cars. Small denominators and
random variation matter. A failure cannot by itself establish a rule effect.
At rank 73, `10290795597` spans 5,407–6,070 (11.73%). Its footprint and
residential means differ by 516.2 cars (5,472.0 versus 5,988.2), against
a maximum seed span of 130. Ranks 74 and 75 also fail. Zero-use nodes were
left unclassified.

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

