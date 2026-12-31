# Where do the extra kilometres come from?

Static SOFTWARE TEST of v25p. No simulation, exam or proposed edits. The
trips are model draws. See FINDINGS.md for measurements,
failures and limits, PLAN.md for the expectations and pass rules.

**Evidence key throughout this folder**. VERIFIED means calculated from the
named files or checked against project code. MAPPED means OpenStreetMap
(OSM) tags and relations in the supplied extract, with no field check.
ASSUMED covers all measurement conventions, numerical cutoffs, proposed
diagnostics and interpretations. No REPORTED city totals enter. UNKNOWN
means the source cannot decide. OUR CHOICE is a documented model rule.
A tag describes the source. A legal turn on the ground needs its own evidence.

## Repeat

From this folder with the supplied Python 3.13 environment and DATA pointing
at the read-only data root. Use one thread. The 87,841 pairs are file
calculations only. The second route planner checks the 26,352 sample.
Run in order and stop on error. Scratch is local and disposable. The pickle
files contain Python objects and should only be read from your own run.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/pylib
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
ulimit -v 2900000
mkdir -p scratch/recheck
g++ -std=c++20 -O3 -fPIC -shared ../../demand/paths.cpp -o scratch/paths.so
python3 -m pytest -q -p no:cacheprovider test_detours.py
timeout 1100 python3 -u prepare.py "$DATA" scratch/recheck
(ulimit -v 2250000 && timeout 700 python3 -u check.py "$DATA" scratch/recheck)
timeout 1000 python3 -u access.py "$DATA" scratch/recheck
timeout 1100 python3 -u study.py "$DATA" scratch/recheck
timeout 400 python3 -u audit.py "$DATA" scratch/recheck
python3 review.py scratch/recheck/places.csv
python3 review.py --sources "$DATA" scratch/recheck/places.csv
python3 review.py --ledger scratch/recheck/trips.csv
python3 review.py --access scratch/recheck/access.csv
diff -q places.csv scratch/recheck/places.csv
```

## Which roads and distances?

VERIFIED from v25p/trips.xml and routes.rou.xml, bench60/trips_100.rou.xml,
v25p/trip_ends.json and old_to_new.json. Join IDs one to one. Check times,
building zones and positions. A street here is one directed SUMO edge.
The translated first piece keeps its name and the last gets suffix ~k
where k is the number of pieces less one (working_v2/control.py). The
translation values themselves are names **before** renaming. Use them
to trace OSM way IDs (working_v2/speeds.py). A way is an ordered list of
OSM points called nodes. Generated local street numbers are not evidence
of an OSM source. For two vanished ramp IDs see PLAN.md and network.py.
Check their downstream junction, coordinate system and projection error
at most 10 m. A lane line is the centre of one driving lane on this map.

ASSUMED. Use the first passenger lane for positions, with the fraction of
SUMO length applied along the drawn line. Use the full translated start
and end streets where unspecified. The chord is the straight line between
these two positions. Follow working_v2/loadtest.py for seed 42 in supplied
route order. Compare sums, so short trips do not dominate. Ordinary metres
exclude lanes inside junctions. The whole-node comparison counts even the
unused ends and takes the chord between the two outer junction centres.
Main includes links (ramps) and excludes residential, living_street,
service, road and unclassified as in streets/trip_ends.py.

VERIFIED code in network.py, prepare.py and ../../demand/paths.cpp.
For each turn require passenger access on the connection, both lanes and
each internal link through the junction. Use length divided by fastest
passenger speed on the incoming road plus travel time along the quickest
allowed chain inside the junction. Round to microseconds. Equal times
prefer shorter internal chains. The last street and unused first part are
constant for fixed ends. Assume free lane changes, no queues or waiting.
The compiled search saves shortcuts to speed up repeated shortest-time
queries, then expands them back into streets. Check times against an
independent search (SciPy Dijkstra) every 10,000 pairs and check each
supplied path against the optimum. The v25p report records loop cleaning.
How much this accounts for individual differences is UNKNOWN. Keep them as measured. Use fresh quickest
paths as the base for the single-change tests on both sides.

check.py also tries SUMO duarouter with Dijkstra (search in increasing
time order) grouping searches with the same start. Preserve departures
and verify every ID and both endpoints. Whole street lengths, no junction
lanes. The optional mean over individual ratios is undefined for zero
chords. Count these and retain them in the totals.

## Which missing moves get tested?

ASSUMED in moves.py and study.py. This is a search for specific symptoms.
It cannot find every possible map omission.

* At the first move from local to main and the last move back, try missing
  passenger turns at that same node. Also try reaching the closest point
  on the nearest opposing main piece with the same street name, within
  35 m of the junction. Opposing means more than about 143 degrees apart
  comparing the arrows from the beginning to the end of each piece.
* Find a return to an earlier junction, or a pass within 35 m of it after
  at least 100 m on intervening streets. Test the absent connection from
  the first arrival to the later departure. A gap is a geometric question.
  Nearby nodes can be on opposite sides of a river or at different heights.
  The distance limit is between junction centres, so a lane-to-lane
  connection can be longer. The search can miss unnamed divided roads,
  unvisited dead ends, gaps in the middle of long streets and wide medians.
* Compute the quickest path with **only this move** allowed in addition.
  This is a calculation in memory. The fastest path either stays unchanged
  or takes the fastest existing path to the incoming road, the new connection,
  then the fastest existing path from the outgoing road. There is no benefit
  to using the same connection twice with positive travel times. Price the
  new connection at 5 m/s in a straight line between lane points. Remove
  unused sections when joining a street partway along. Reject bypasses
  past the actual trip ends. Require both time and distance to fall.
  Also require the measured route to contain the same access transition
  at that boundary, or the two roads of the return in order with the
  intervening distance required above. A return seen only on the fresh
  quickest path gets no credit.
* Overlapping savings cannot simply be added. Give each car its single
  largest distance saving, keeping the first in a tie. Cap that credit
  at the positive excess over the chord and at the positive difference
  between supplied and hypothetical length. Rank directed moves by the
  sum of these credits for building trips. Trips using a place as their
  second biggest saving do not contribute there. This is a conservative
  accounting convention, with no claim that any move should be built.

## How to check the split

ASSUMED in split.py. Account for distance **including** junctions. First
charge the credited amount for a return to turning round. At a local/main
boundary count it as blocked only for an absent left turn (counterclockwise
between street arrows) or a crossing to an opposing main road. Require
that the actual main road points against the trip's straight direction
and the tested main road points with it. Treat arrivals symmetrically.
Street arrows use the whole piece, which may be curved. Other access
credits go in rest. The evidence and place sums include these too.

For credited cars, split what remains along the tested alternative.
Include the new connection in the incoming piece. Put the difference
between supplied and quickest distance and any uncredited saving in
rest. Without a positive credit, split the supplied route throughout.

For each remaining street plus following turn subtract progress in the
straight-line direction. For example, driving 100 m sideways adds 100 m.
Going 100 m directly backwards adds 200 m. All progress sums to the
chord, or zero for coincident ends. Measure progress via junction centres
and the new joining point. Distance and progress can use slightly different
lines, so some terms can be negative. A repeated junction encloses a loop.
Ignore ends of streets the car did not reach, including partial joins.
Count the loop and the roads on both sides of an explicit SUMO U-turn as return
before assigning local streets leading to the first main street and those
after the last. Split all-local paths at half the number of pieces, rounding
the first half up. Everything else stays in rest. This is an additive
allocation, not five independent experiments.

VERIFIED outputs in scratch/recheck. trips.csv has main and building rows per car.
Metres driven equal chord plus the five columns small_start through rest.
The same excess over the chord is also divided among three cause columns.
The placed_m column overlaps these sums. Only the credited amount can
get a source other than UNKNOWN. The final fields give the move, join positions and time saved.
pairs.csv gives signed building minus main values in metres. Add the
chord change and the five changes to get the change in driving. Subtract
the junction change to get the ordinary street difference. audit.py checks
each identity, the number of pairs and the unrounded amounts contributing
to the rounded places.csv. It recomputes the chord, checks cause columns
separately, replays every credited move and checks the source fields.
It also checks all 40 leading examples with full SciPy searches from
both ends. These use the same passenger turn table as the study.

## Reading places.csv

VERIFIED totals under these rules. A car-kilometre is one car travelling
one kilometre. A row groups the same incoming and outgoing roads at
the same two join positions. Two moves with different unused lengths
can therefore share road IDs. Where cars found the same connection in
different ways, a vertical bar separates labels. The three columns
ending in _km for the causes preserve their individual contributions.
Seconds are the independent time differences for credited
cars, before distance caps. The example is one contributing vehicle ID.
Coordinates locate the start of the trial connection. incoming and outgoing
are SUMO street IDs. near is the main road taken at the boundary in the
original quickest path. node_in and node_out are SUMO junction IDs, which
can be generated or merged. For a partway join see the unused tail and
head lengths. The closest OSM node and its distance are for orientation
only. Blank way numbers mean the source way could not be found. Tag
columns show selected tags. relations_at_nodes lists simple restrictions
near those IDs, including rules for different movements.

MAPPED data from OpenStreetMap contributors, ODbL, osm/roads.json and
osm/relations.json (2026-12-30). VERIFIED attribution code in evidence.py.
Match a restriction by exact via node, from way and excluded to way (or
a different to way for an only rule). Exclude conditions, exceptions,
ambiguous same-way cases and complex relations. A ban may be missed at
a merged junction. For a divided road require separate named opposing
ways with explicit one-way tags for both participating roads. Those are
the incoming and outgoing main roads on a return or the near and far main
roads at a crossing. Each tested road position must lie within 35 m of
its tagged OSM line. Compare the original way directions for up to 10 m
on either side of the closest points. Require opposing arrows there too,
each pointing along its SUMO street within 90 degrees. This identifies
mapped layout. nearby_layout lists other evidence at the two original
nodes, using 74,700 m per degree east and 111,200 north. The nodes can
be far from a partway join. This context alone earns no credit.
A physical barrier, crossing permission or absence of other map errors
does not follow. The OUR CHOICE reversal check uses the net header and
exact reversed endpoints on one source way, unless a simple restriction
at the junction complicates the result. These are model attributions.
Missing tags, a bridge nearby or a short geometric gap alone leave the
cause UNKNOWN.

## Building access

VERIFIED in ../streets/trip_ends.py. The draw pools home and destination
weights by zone over street samples, usually within 150 m by straight
line, with a nearest fallback up to 200 m and a zone fallback. The draw
is of a directed street point. There is no per-trip building identifier
or driveway side. Even an apartment close to the assigned road may have
contributed no weight to this particular trip.

ASSUMED screens in access.py on the fresh quickest building paths. The
reverse screen looks for the same source way between the same two nodes
travelled in reverse later (or earlier for an arrival). Project the
endpoint onto that reverse line and reroute with only that end changed.
This moves the position too, sometimes considerably. It tests direction
and location together.
Require positive savings of both metres and seconds. The across screen
uses the closest eligible home or work building point within 150 m of the
assigned position in the recorded zone (ub_buildings.parquet, existing
weights, nearest centre in city/data/zones.csv). This proxy excludes
places. Require its nearest passenger street anywhere in the net to
match the assigned piece in either direction. Look across the point at
more than 120 degrees from the nearest point on that street for another
local road within 150 m, no shared endpoint or way, same zone, at least
5 m long and in the largest group reachable in both directions by car.
If the assigned line is less than 1 m from the proxy, the side is
ambiguous and this screen gives no flag. Try the nearest such piece,
including its eligible reverse between the same two nodes on the same
way. Require at least 500 m
on the quickest route between positions in trip order, at least 500 m
shorter whole trip and positive time saving. This uses continuous
positions, not a new draw. None of these screens demonstrates an access
error. True entrance counts remain UNKNOWN.

scratch/recheck/access.csv gives examples for both screens. Side 0 is a start
and 1 an arrival. Positions are metres along the two directed streets.
shift_m is the straight distance moved. For across, route_gap_m is the
length along the quickest route between the two positions. These can
differ greatly on a divided road. Building rows count from zero and refer only to proxies. A car can pass
both screens or have two flagged ends. Do not add any savings here to
the detour split.
