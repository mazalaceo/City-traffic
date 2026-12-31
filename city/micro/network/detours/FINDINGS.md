# Findings: why are trips from buildings less direct?

**In plain words.** The same cars drive 129,660 km more per morning hour of trips when they start and end at buildings instead of on main
roads (87,841 trips, map v25p, not accepted; route calculation only, SOFTWARE TEST). Where the extra comes from:

| part | km | share |
|---|---:|---:|
| start and end are really further apart (straight line) | 42,306 | 33 % |
| small streets at the start and the end | 43,576 | 34 % |
| turning round, loops | 9,771 | 8 % |
| sent the wrong way first, because a turn or crossing is missing where the small street meets the main road | 6,374 | 5 % |
| the rest, not explained | 27,633 | 21 % |

At the 40 places with the most extra driving, 24 are divided roads on OpenStreetMap and 16 are unknown. None could be shown to be a mistake of
our map. That is not proof that the map is right: about 90 % of the extra indirect driving has no cause we can name.
No turn is added because of this study. **Checked in review:** tests pass, and a full repeat gave the same `places.csv`, byte for byte.

The rest of this page is the detailed report.

## Detours from building trips, reviewed

Static SOFTWARE TEST on v25p. No simulation, map change or exam. Nothing
here measures traffic in Ulaanbaatar. See
[the guide](README.md) for methods and
[the plan](PLAN.md) for the rules written
before comparisons. VERIFIED numbers below come from the file calculations
listed here. ASSUMED covers route costs, geographic screens, attribution
and interpretations. MAPPED means the supplied OpenStreetMap extract,
not a street check. No REPORTED city figures used.

**VERIFIED summary.** On the same 87,841 trips the building endpoints
add 129,660 km of model driving including junctions. Of that increase,
42,306 km is additional straight distance and 87,354 km is additional
indirect driving. Under the reviewed attribution rules, 89.95% of the
latter remains UNKNOWN. The brief's two ratios still fail replication.

## What changed in review

VERIFIED against the original scripts, the rerun and the tests below.
I kept the original thresholds and corrected these problems.

* The old split could mark a loop through an unreached junction on a
  partial street. It also used an alternative path even when the car
  had zero credited saving. Uncredited cars now use their supplied paths.
* The old blocked category included every winning boundary change. The
  revised screen requires an opposing crossing or missing left and a
  switch from a backward to a forward main-road heading. The supplied
  path must show that access transition or the specific return for the
  trial to count. This matters because the fresh routes differ.
* The old table could count the same physical connection twice. I now
  combine the same pair and join positions across approaches. Different
  positions on the same two streets stay separate.
* The old MAPPED category included pairs of opposing OSM roads simply
  touching two nodes. Those tags remain visible as context. Divided-road credit now
  needs a direct match to the participating roads and a check against
  their original geometry. The previous 35-of-40 claim cannot be used
  as a count of proven causes.
* The old access code could accept a different piece anywhere along the
  nearest eligible way within the search. Restricting it to the nearest
  piece or its reverse removed 98 flags at the trip level. The old
  statement that only direction changed was also too strong.
* The independent SUMO check previously set all departures to zero. It
  now preserves and checks each departure. All four sets of printed
  ratios were unchanged. The earlier sums alone could mask a
  wrong category offset by another column. The new audit replays credited routes.

## What the comparison can establish

**VERIFIED replication FAIL.** Using positions from the trips, route
metres outside junctions divided by straight metres give 1.050 and 1.166
for the same 26,352 IDs drawn with seed 42. Main-road kilometres rise
10.57%. The targets were 1.06, 1.19 and about 12%. Counting entire streets
and using junction centres reproduces the second rounded ratio. Neither
the exact distance convention nor a previous route file for the translated
ends accompanied the brief. The reported lift counts were not tested.

| VERIFIED sample, sums in km | Main ends | Building ends |
|---|---:|---:|
| Straight | 159,295.398 | 171,990.336 |
| Streets outside junctions | 167,333.903 | 200,530.909 |
| Inside junctions | 26,296.394 | 32,177.936 |
| Main streets including links, outside junctions | 167,181.039 | 184,854.614 |
| Ratio including junctions | 1.215542 | 1.353034 |

VERIFIED independent check. SUMO duarouter gives 1.049094 for whole
translated streets divided by outer junction distance. Main-road driving
then rises 10.842% on whole streets, or 10.894% excluding links.
Averaging individual whole-street ratios instead gives 1.064412 for main
ends (eight zero chords undefined) but 1.279217 for building ends.
The quoted pair does not reproduce with a common convention tested here.

VERIFIED translation FAIL if taken literally. The two
`-AddedOffRampEdge` starts 39886950 (861 cars) and 81339374#2 (284)
are missing under the old names. ASSUMED use the last new piece of
their parent, verified by downstream junction and projection from bench60
after adjusting map offsets. Both old start points lie 3.2 m from the
corresponding new lane. Keep all 87,841 cars with their departures.
VERIFIED 18,795 supplied building paths differ from fresh shortest-time
paths. The files do not establish how many differences came from routing,
loop treatment or ties.

## Where the distance goes

VERIFIED all pairs. The ordinary street difference is 110,099.191 km.
Another 19,560.719 km is inside junctions. Include those lanes in
the accounting below so passing a junction has a distance. Over 42,000
km of the increase already comes from the endpoints being farther apart
in a straight line. Relocating a trip within its zones can change both
its length and direction.

| km, signed accounting | Main | Building | Building less main |
|---|---:|---:|---:|
| Straight between actual ends | 532,057.219 | 574,363.530 | 42,306.311 |
| Small streets at start | 0 | 25,711.937 | 25,711.937 |
| Small streets at end | 0 | 17,863.781 | 17,863.781 |
| Blocked main-road access, either end | 0 | 6,373.519 | 6,373.519 |
| Turning round, loops and near returns | 2,660.667 | 12,432.086 | 9,771.419 |
| Rest | 111,619.077 | 139,252.021 | 27,632.944 |
| **Total driving** | **646,336.963** | **775,996.873** | **129,659.910** |

VERIFIED before rounding. Each car balances separately. The five terms
from small streets through rest sum to the excess over the straight line.
ASSUMED they measure distance less forward progress. The two small-street
terms together account for about 43,576 km of the paired increase in
excess. Rest includes the middle of the route, boundary savings without a
verified change of heading and differences in route accounting.
How much is due to the choice of faster streets remains UNKNOWN.

VERIFIED the blocked column covers 7,133 building trips. Another
1,190 credited boundary cases lack the required directional evidence.
All boundary credits together are 7,012.947 km. The old blocked total
of 7,050.555 km did not require backward travel. For a car with a credit,
the other terms measure the remaining alternative route plus the
adjustment to the supplied length. They are not independent savings.

## What can be attributed

VERIFIED totals under ASSUMED rules, km including junctions. MAPPED
means evidence for the road layout or rule. OUR CHOICE means the model
suppresses a reversal. Neither is proof of what is possible on site.

| Excess over straight | MAPPED | OUR CHOICE | UNKNOWN | Total |
|---|---:|---:|---:|---:|
| Main ends | 290.904 | 279.671 | 113,709.168 | 114,279.744 |
| Building ends | 6,830.759 | 2,516.398 | 192,286.186 | 201,633.344 |
| Signed change | 6,539.855 | 2,236.726 | 78,577.018 | 87,353.600 |

VERIFIED sums use unrounded values. The previous building excess and difference were both
0.001 km below the values rounded after summation. The ledger keeps 213 main trips with
slightly negative excess (−0.313 km altogether). SUMO lengths, a choice
of lane for the endpoints and internal turn lengths need not describe
exactly the same line. No trip was removed or clamped to fix this.

ASSUMED extreme assignments. If all unknowns go to either category,
building excess is 6,831–199,117 km MAPPED or 2,516–194,803 km OUR CHOICE.
For the **paired increase in excess**, assigning unknowns the same way
on both sides gives 6,540–85,117 km MAPPED or 2,237–80,814 km OUR CHOICE.
These endpoints trade off. They are scenarios, not confidence limits.
The separate 42,306 km chord change is not a road detour. Of the
87,354 km change in indirect driving, 89.95% remains UNKNOWN.

## Places to review

VERIFIED [places.csv](places.csv) covers 7,205
distinct trial connections, down from 7,532 approach rows. Grouping the 7,207 new
approach rows by connection removes two duplicate entries. Rank 3089
has mixed evidence, retained in separate km columns. Each car contributes
at most once. The largest eligible saving is capped at the positive
excess and the saving against the supplied route. Of the faster and
shorter trials, 5,470 lacked the matching transition or return on
the supplied building route. These are trial counts, not distinct cars.

VERIFIED 13,991.473 km located on 27,356 building trips. This leaves
most distance unlocated. The top 40 account for 4,218.482 km on 3,169
trips. Of these, 24 have MAPPED opposing named one-way roads
(2,325.076 km), 16 are UNKNOWN (1,893.406 km) and none meets the OUR
CHOICE test. In the previous analysis the net UNKNOWN share was 87.6%.
These changes reflect stricter evidence and route checks on the same
input trips. They do not establish that a street is blocked.

* MAPPED rank 1, ways 1327917562 and 1009872257 at the Налайх road,
  308.039 km for 85 cars. Crossing permission is UNKNOWN.
* UNKNOWN ranks 2–4, 11, 12, 16, 23, 34, 37 and 39 have opposing
  one-way roads at the two nodes but lack a match to both participating
  ways. Ranks 2–4 near Толгойтын and Москвагийн together account for
  764.056 km for 681 cars. Rank 2 nodes 12431189211 and 12431189219
  touch ways 1343517836 and 1343517839, yet the trial starts on
  converted piece 1335082424. Nearby tags cannot close that gap.
* UNKNOWN rank 9. The MAPPED one-way tags on 1010548325 and 1010547177
  pass the name check but the original geometry check fails. The nearby
  nodes instead touch 1189202424 and 1010548324.
* MAPPED tags, UNKNOWN cause at rank 10. Ways 1544030724 and 103363134
  are one-way on different named roads. The two nodes also meet separate
  one-way branches 845230974 and 845230978. No direct crossing is established.
* UNKNOWN ranks 14 and 21 are opposite tests by MAPPED bridge 27850188
  (layer 1) and one-way 972722160. Relation 5315183 at 281052169 bans
  a U-turn between 1010690227 and 103363138, a different pair.
* UNKNOWN rank 24. The merged junction includes MAPPED links 885403604
  and 906789836 and several trunk pieces. Its exact correspondence to
  a movement from 442508176 is unclear. UNKNOWN rank 33 has MAPPED bridge
  1544030722 and bridge link 845230984 at 14045751495 near a merged
  junction on 111314539. Whether the levels allow a turn is unclear.
* VERIFIED first OUR CHOICE is rank 71, reversal on way 50444348 at
  4465643853. The v25p header suppresses U-turns except at dead ends.
  Under the ASSUMED exact-reversal test 4,663 connections fit that
  converter rule. Whether a driver can actually turn there is UNKNOWN.
  MAPPED direct restriction matches account for just 11 moves and
  39.227 km, including no-left relation 14108031 at rank 172.

VERIFIED limitation. The roads download has 1,921 main-road ways and
19,051 nodes. It does not supply all local ways, rivers, railway lines,
fences or the build history of individual access cuts. Generated IDs
cannot be treated as OSM IDs. A gap can be a genuine obstacle or a
conversion choice. The experiment tests a single hypothetical connection
in memory. It cannot establish that a faster turn exists. No turn is
proposed.

## Access to buildings

VERIFIED from city/micro/network/streets/trip_ends.py
(weights_by_zone, draw and the trip writer) and v25p/trips.xml.
The program pools weights by zone, normally sharing them by street
length within 150 m. It draws directed street points, with fallbacks.
There is no individual building or entrance field. A count of actual
wrong-side assignments is **UNKNOWN**. Neither screen below establishes
that the real driveway is on the other side.

VERIFIED under ASSUMED screens on fresh quickest building routes.

* The nearest eligible same-zone building proxy is within 150 m for
  87,749 starts and 59,269 arrivals. Its nearest passenger street matches
  the assigned piece in either direction for 62,821 starts and 11,533
  arrivals. The screen finds another local piece across the proxy for
  4,164 starts and 700 arrivals **on 4,831 distinct trips** with at
  least 500 m of road travel between points, at least 500 m saved
  and positive time saved. The earlier test flagged 4,929 trips.
* v45545, proxy row 216258, start 1000000050753 to 1000000050735.
  The points are 71.63 m apart, 1,026.35 m by the quickest route.
  The changed trip saves 509.82 m and 136.98 s. v51337, row 244586,
  arrival -1000000045946 to 1000000045895. The points are 94.27 m
  apart, 828.35 m by road. The change saves 601.48 m and 44.08 s.
  Rows start at zero and the proxy may be unrelated to the car.
* 34,281 cars use the reverse piece and save time and distance by
  projecting an endpoint onto that piece. These 20,008 starts and
  18,512 arrivals include 110 starts and 209 arrivals moving more
  than 10 m. The largest shift was 149.16 m. For v789 changing the
  arrival from -1000000043789 at 81.2 m to 1000000043789 at 11.18 m
  moves the point 3.20 m and saves 475.44 m.
* 2,400 trips pass both screens. Neither screen changes the measured
  trips or contributes any savings to the distance split.

## Files and reproduction log

VERIFIED files under `city/micro/network/detours/`. network.py reads the
passenger graph and calls the existing compiled search. prepare.py matches
and routes trips. check.py is the independent sample check. moves.py
tests one missing move at a time, split.py accounts for distance and
evidence.py reads tags and restrictions. study.py produces the ledgers
and places.csv. audit.py checks the ledgers, review.py checks the ranking,
access.py screens trip ends and test_detours.py contains the small maps.
README.md explains the calculations, scratch files and commands. PLAN.md
records the checks. Only the ranked table is committed among the generated
data. The larger per-car tables can be regenerated locally.

VERIFIED commands from the repository root, with DATA set to the supplied
read-only data root. Outputs below are excerpts. Routing and other heavy calculations ran serially under the
thread settings and per-process memory limits shown. Peak KiB is the
Python process maximum resident memory in units of 1,024 bytes. No
combined measurement of SUMO and its Python caller is claimed.

```sh
cd city/micro/network/detours
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/pylib
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
ulimit -v 2900000
mkdir -p scratch/recheck
g++ -std=c++20 -O3 -fPIC -shared ../../demand/paths.cpp -o scratch/paths.so
timeout 1100 python3 -u prepare.py "$DATA" scratch/recheck
```

```
streets, turns 98898 204978
39886950-AddedOffRampEdge 39886950~12 88.8 offset m 3.2
81339374#2-AddedOffRampEdge 81339374#2~3 183.34 offset m 3.2
literal translation missing {'39886950-AddedOffRampEdge': 861, '81339374#2-AddedOffRampEdge': 284}
building paths differing from supplied 18795
26352 main km chord/street/junction/main 159295.398 167333.903 26296.394 167181.039 ratio street/with-junction/whole-node 1.050463 1.215542 1.048744
26352 building km chord/street/junction/main 171990.336 200530.909 32177.936 184854.614 ratio street/with-junction/whole-node 1.165943 1.353034 1.189307
main km rise % 10.5715 FAIL
87841 main km chord/street/junction/main 532057.219 558438.997 87897.966 557918.603 ratio street/with-junction/whole-node 1.049584 1.214788 1.047871
87841 building km chord/street/junction/main 574363.53 668538.188 107458.685 616277.927 ratio street/with-junction/whole-node 1.163964 1.351055 1.187348
main km rise % 10.4602 FAIL
peak KiB 1174424
```

```sh
(ulimit -v 2250000 && timeout 700 python3 -u check.py "$DATA" scratch/recheck)
timeout 1000 python3 -u access.py "$DATA" scratch/recheck
python3 review.py --access scratch/recheck/access.csv
```

```
Success.
control IDs, departures and endpoints checked 26352
main whole/node, whole/tips, mean/node, main km with/without links 1.048744 1.050635 1.063885 167218.83164 165923.94568 undefined individual ratios 8
supplied whole/node, whole/tips, mean/node, main km with/without links 1.189307 1.189298 1.279217 185417.76616 184098.92481 undefined individual ratios 0
fast building whole/node, whole/tips, mean/node, main km with/without links 1.188096 1.188087 1.276526 185184.89073 183791.00645 undefined individual ratios 0
SUMO main whole/node, whole/tips, mean/node, main km with/without links 1.049094 1.050986 1.064412 167281.13393 166013.61202 undefined individual ratios 8
whole main km rise % with/without links 10.842 10.894
{('near', 0): 87749, ('nearest', 0): 62821, ('near', 1): 59269, ('reverse', 1): 18512, 'reverse': 34281, 'both screens': 2400, ('reverse', 0): 20008, ('nearest', 1): 11533, ('across', 0): 4164, 'across': 4831, ('reverse shift over 10 m', 0): 110, ('reverse shift over 10 m', 1): 209, ('across', 1): 700}
peak KiB 1310576
across cars 4831 ends {'0': 4164, '1': 700} max shift 272.34
reverse cars 34281 ends {'1': 18512, '0': 20008} max shift 149.16
both screens 2400
```

VERIFIED pytest before the edits gave `11 passed in 0.78s`. The same
command below runs all original cases plus the new regressions. The
new cases cover partial streets, zero credit, heading and route matches,
unrelated one-way tags, original geometry, different pieces on a way,
a one-move graph solved separately, control IDs and departures, incorrect
evidence columns and repeated connections.

```sh
python3 -m pytest -q -p no:cacheprovider test_detours.py
timeout 1100 python3 -u study.py "$DATA" scratch/recheck
timeout 400 python3 -u audit.py "$DATA" scratch/recheck
python3 review.py scratch/recheck/places.csv
python3 review.py --sources "$DATA" scratch/recheck/places.csv
python3 review.py --ledger scratch/recheck/trips.csv
```

```
21 passed in 0.60s
ways nodes rule nodes 1921 19051 69
main {'turn': 4164, 'positive': 12307, 'credited': 4895, 'gap': 8143}
building {'cross': 38840, 'positive': 74831, 'turn': 34471, 'credited': 27356, 'gap': 30215, 'not on supplied route': 5470}
movement rows 7207 max error m 2.1827872842550278e-11 peak KiB 1025284
distinct connections 7205
PASS pairs 87841 sites 7205
counts {'building replays': 27356, 'main replays': 4895, 'independent examples': 40, ('main', 'negative'): 213, 'MAPPED': 24, 'UNKNOWN': 16}
placed km {('turn', 'OUR CHOICE'): 2516.398, ('cross', 'MAPPED'): 6444.658, ('gap', 'UNKNOWN'): 3766.553, ('turn', 'UNKNOWN'): 355.492, ('gap', 'MAPPED'): 346.875, ('cross', 'UNKNOWN'): 522.272, ('turn', 'MAPPED'): 39.227}
km {'street': 110099.191, 'junction': 19560.719, 'driven_m': 129659.91, 'chord_m': 42306.311, 'small_start': 25711.937, 'small_end': 17863.781, 'blocked': 6373.519, 'return': 9771.419, 'rest': 27632.944, 'MAPPED': 6539.855, 'OUR CHOICE': 2236.726, 'UNKNOWN': 78577.018, ('main', 'negative'): -0.313, ('top40', 'MAPPED'): 2325.076, ('top40', 'OUR CHOICE'): 0.0, ('top40', 'UNKNOWN'): 1893.406}
peak KiB 833936
connections 7205
top 40 40 trips 3169 km 4218.482
ranks 2-4 3 trips 681 km 764.056
matched rules 11 trips 165 km 39.227
all 7205 trips 27356 km 13991.473
causes {'MAPPED': 1139, 'UNKNOWN': 1402, 'OUR CHOICE': 4663, 'MAPPED | UNKNOWN': 1}
top 40 unknown ranks [2, 3, 4, 9, 10, 11, 12, 14, 16, 21, 23, 24, 33, 34, 37, 39]
first OUR CHOICE 71
way classes {'primary': 416, 'trunk': 310, 'tertiary': 578, 'secondary': 364, 'trunk_link': 111, 'primary_link': 113, 'tertiary_link': 8, 'secondary_link': 21}
ledger counts {'main': 87841, 'building': 87841, 'building other access': 1190, 'building blocked': 7133}
building km {'MAPPED': 6830.759, 'OUR CHOICE': 2516.398, 'UNKNOWN': 192286.186, 'boundary savings': 7012.947}
main km {'MAPPED': 290.904, 'OUR CHOICE': 279.671, 'UNKNOWN': 113709.168}
building excess km 201633.344 unknown % 95.36
MAPPED km 6830.759 to 199116.946
OUR CHOICE km 2516.398 to 194802.584
difference excess km 87353.6 unknown % 89.95
MAPPED km 6539.855 to 85116.873
OUR CHOICE km 2236.726 to 80813.744
```

VERIFIED the old comparison of the two saved *earlier* tables with
`python3 review.py scratch/places.csv scratch/initial.csv` returned
`PASS unchanged ranks and savings 7532`. That check pertains only to
the earlier evidence review. The corrected study intentionally uses
scratch/recheck. Historical failures in the previous report included
a SUMO allocation error and division by a zero chord. I reran the
working bulk Dijkstra check with explicit zero counts. I did not try
to recreate the allocation failure.

```sh
cp scratch/recheck/places.csv places.csv
diff -q places.csv scratch/recheck/places.csv
python3 -m pytest -q -p no:cacheprovider
git diff --check
```

VERIFIED the two diff checks had no output. The full detours suite gave
`21 passed in 0.52s`. No other project test suite was run.
