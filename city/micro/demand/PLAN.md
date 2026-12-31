# Before comparison

ASSUMED design for an offline SOFTWARE TEST. No simulation, no city or map acceptance.
Use the frozen IDs and times and the supplied v24 zone labels. Check their join.
Keep all trips. Compute routes in batches of at most 25,000, one thread.

Pass the implementation only with identical zone pairs by car and by total,
unchanged times, valid in-zone positions outside junctions, no prohibited street
(including any identifiable bridge or ramp), legal passenger routes for every
trip, repeatable draws and passing tests. Report any gap in bridge evidence
separately. No claim of street-level safety without a complete inventory.

ASSUMED reference uses the current building and place weights and 150 m spread
with common eligibility safeguards. Compare four changes separately.

* Footprint for eligible homes, ignoring floors.
* Higher residential case including unknowns, with upper quartile floors
  by class or size for missing values.
* Restrict homes to residential evidence, giving unknown use zero home weight.
* Destinations from mapped places alone, equal weight per selected place.

Keep streets fixed across weight tests. Account for missing support and fallback.
Five paired draws per rule, seeds 42, 7, 19, 73, 101. Compare with the supplied
v24 positions and between rules. Count distinct cars crossing each SUMO junction
along quickest empty-road paths. Rank by mean across rules and seeds. List
the top 20 and also both junctions in working_v2 even if outside that list.

ASSUMED provisional robustness test per junction. Pass if maximum minus minimum
across all 25 counts is at most 10% of their mean. Also report the spread of
five-draw rule means and within-rule ranges so random variation is visible.
This tests sensitivity of counts, not rank, capacity, queues or actual traffic.

ASSUMED expectation. Many more street counts than square counts will change.
Removing unknown homes could leave entire zones without support. Expect most
top junctions to pass, but some near large trip sources or destinations to fail.
Expect both highlighted junctions still to attract thousands of routes.
No load outcome selects a rule.

Implementation choice before measuring loads (ASSUMED). Use a static directed
street graph with passenger turns and internal lane times. Cross-check fastest
paths against independent Dijkstra distances. The duarouter timing probe on the
first 25,000 input trips took 43 s, so reloading for 100 batches risks the time
limit. Use local single-lane streets up to 30 km/h, reject named/tagged bridges,
ramp indicators and possible grade separations. No original service distinction
survives conversion. Keep only interior positions away from junction shapes.

## Supplemental check, declared after seeing the top 20

VERIFIED (junctions.csv) all 20 pass and are close together. To avoid assuming
other streets behave like this corridor, scan the already saved 25 counts at
every used junction with the identical 10% rule. Report the highest-ranked
failure and separate mean shifts from variation between draws. ASSUMED
expectation is some failures away from the corridor, particularly for low
counts. No rerouting, re-ranking definition change or threshold change.

## Review before repeating the study

ASSUMED expectation after reading the submitted results. Rebuilding the
helper and running all tests and the unmodified study should reproduce
all seven submitted tables exactly, including the first failing rank of 73.
Pass the reproduction only if every test passes, every draw completes,
and diff reports no changes. Keep the original thresholds and all 25 draws.
Compare any repairs with this baseline and explain any differences.
A reproduced table alone cannot establish that its inputs are valid.
Expect the main uncertainty to be missing bridge evidence. Verify the evidence
behind the original report and leave absent information unknown.

## Additional checks before testing corrections

ASSUMED the first and last frozen streets should be among each labelled
zone's eight connectors under city/scripts/model.py build_graph. Check both
sides for every ID using only links.csv, zones.csv and trip records.
Expect overlap between zones. Any incompatible label fails the join.
Expect some missing bridge metadata and possibly additional candidates to
exclude when testing all lanes for crossings. Require all eligible points to
pass the stricter access checks. Do not infer physical absence of bridges
from missing tags. If eligibility changes, report the sizes and rerun every
draw with the new screen. Do not tune the screen to obtain similar loads.

ASSUMED expect no changed endpoint on a paired rule's unchanged side.
Require exact equality of street, position and coordinates before reporting
this. Check fallback concentration and the published movement and junction
summaries against actual counts. Retain every existing check. Require a
second run of the repaired study to reproduce every result file.

## After the unchanged-side check failed

VERIFIED first corrected run stopped at footprint seed 101 with a changed
destination. The submitted raw draws reconstructed in scratch/before show
four changed destinations on supposedly fixed sides. The old collision
handler always redrew the destination. Correct it by freezing the paired
reference choice on the unchanged side and redrawing only the experimental
side on a collision. Reference still retries the destination. Keep 20 retries
and fail if unresolved. ASSUMED expect zero changed fixed ends and few
count differences. Require exact raw equality on all 20 paired draws,
all original tests and robustness criteria and identical repeat output.

## Routing diagnostics for the review

ASSUMED expect the earlier graph probes to find legal paths again for
20,000 random vertex pairs and three batches of 25,000 pairs drawn from
eligible points. Require endpoint and turn validation and matching SciPy
times for the first query in each batch. Expect the original 25,000-trip
duarouter timing probe to finish and return all 25,000 routes with matching
IDs and endpoint streets. Use the local projection and SUMO data paths.
No time target or congestion comparison. These diagnostics do not supply
any trip ends or counts for the study.

## Evidence check on floor assumptions

ASSUMED expect the old small-home and apartment defaults to be close to
the recorded medians. Compare 1, 9, 1 and 5 floors to the eligible group
medians. Report exact matches and misses without changing the rules.
Require the four sample sizes to match inputs.json. Missing records cannot
be validated by this check. No new trip comparison.

VERIFIED the timing probe matched all IDs and streets but printed projection
warnings. ASSUMED expect the bundled SUMO projection database to clear those
warnings without any route change. Check again for all 25,000 trips and
require identical route sequences for this diagnostic.
