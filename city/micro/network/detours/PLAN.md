# Before the comparison

ASSUMED. Static SOFTWARE TEST. Expect higher distance per straight kilometre
and more main-road driving with building ends, with much left UNKNOWN.
Use the seed 42 sample in working_v2/loadtest.py on the supplied building
routes, match IDs and departures. Also account for the full files. No simulation.

* Replication passes if sums of ordinary edge metres divided by sums of straight
  metres round to 1.06 and 1.19 on the sample and main-road km rise by
  11 to 13 percent. No metric specified in the brief beyond route and
  straight line. Use partial ends at the recorded positions, full translated
  roads where positions are unspecified. Also report including junctions
  and the effect of ignoring positions. Expect junctions to matter.
* Keep all 87,841 pairs, 26,352 in the sample. Fail on duplicate/missing IDs,
  unmatched departures, invalid paths or positions or an accounting error
  over 0.00001 m per trip. Report the literal translation failure separately.
  For two vanished ramp starts use the last piece of the parent with matching
  downstream junction, projecting the original start onto it.
* Use empty-road times with passenger turns. For a candidate connection
  require a faster path with only this move added in memory and positive
  distance saving before crediting it. Expect some long returns near divided
  roads. A saving alone never establishes the cause. Check arithmetic
  independently for route totals, the split and evidence classes.
* ASSUMED entrance screen. Expect no identifiable building per trip.
  Check for trips which actually double back past an endpoint on its
  reverse street and would save distance and time with only its direction
  changed. Also check nearby distinct roads and building points for
  possible access from another side. Neither proves a real entrance.

## After the first ratio check, before place calculations

VERIFIED first replication failed (see report). Keep that rule. ASSUMED further
checks. Expect some effect from whole streets vs actual ends, using a different
router, and counting links. Check sample whole streets with lane tips,
junctions, average per-car ratios and the SUMO route planner on translated
ends. A separate match requires the same rounding as above.

For causal accounting use distance including junctions so a missing turn
cannot save distance simply by omitting the junction. Consider actual returns
and also opposing main roads at first entry or last exit. Test only one
move at a time, rank by largest saving per building trip to avoid double
counting. Show the remainder and the signed difference to the paired
main-road case. A paired control can have its own returns. Expect most
causes to stay unknown. ASSUMED near means 35 m, a gap return skips
at least 100 m of street, a crossing is driven at 5 m/s. For the separate
access screen require a same-zone building point within 150 m, nearest
street at that point, another local street across it within 150 m,
at least 500 m by road between the two or no route, and at least 500 m
and positive time saved from the alternative end. Expect a minority.

## After the first place list, before evidence review

VERIFIED. The v25p net header explicitly suppresses turnarounds except
at dead ends. The first classification missed this and only checked the
two travelled ways for a divided road. At some gaps the streets on each
side are different from the two being joined. ASSUMED. Also check the
original ways touching the two exact OSM nodes, requiring both named alike,
explicitly one-way, within 35 m in OSM and opposing (dot product below
-0.8 for unit direction vectors). Expect more MAPPED places. For missing
reversals on the same way between the same two junctions, flag OUR CHOICE
when the header rule applies and no simple restriction at that node
complicates the inference. Expect a nonzero count. Keep all distances,
place order and accounting checks unchanged. This classification concerns
source of model geometry or filtering. Real crossing rights stay unknown.

## Independent review before rerunning the study

ASSUMED. Retain every earlier check. Expect all eleven original tests to
pass and both literal translation and ratio replication to fail again.
Rebuild the library and use fresh output. Require unchanged pair counts,
routes measured on identical input ends, and identical printed ratios to
six decimals before accepting replication of our own calculation. Repeat
the independent SUMO comparison and both access screens. Expect some
evidence labels to be less certain on closer inspection. Check whether a
trial actually bypasses a blocked direction. Verify single-change results
against independently solved small graphs. Require a new regression test
for each corrected logic error. Check every ranked move against its cars,
the selected road pair and source data and every ledger against its route.
Report any change in rankings, categories or screens with its reason. A
quicker imaginary crossing or the mere presence of a one-way street
nearby cannot decide the cause.

### Review criteria before the corrected place and access runs

ASSUMED. For a measured route require the tested access transition at the
same boundary or the same ordered return in the supplied path. Keep the
existing fastest-path test and caps. Count wrong-way access only for a
missing left or opposing crossing when the original main heading runs
against the trip and the tested one runs with it. Put other boundary
savings in rest. Locate loops only between reached junctions. Combine
identical connections (same directed pair and join positions). Require
both opposing tagged roads to participate in the actual and tested move
before crediting divided-road layout. Keep nearby ways as context.
Expect fewer MAPPED km and fewer blocked km. For access require the
closest alternative piece or its reverse, not just its way number. Expect
fewer or equal flags. Pass only if all screens use the full ID set and
the audit passes, with no tolerance change. Recheck the secondary router
with actual departures. Expect its whole-street numbers to be stable.

ASSUMED source check for divided roads before the new study. Verify both
chosen lane points against their own original OSM way lines within 35 m.
Compare the directions on those lines within 10 m along either side of
the nearest points, respecting reversed one-way tags. Require opposing
arrows as before and a positive alignment with each SUMO road. Expect
some mismatches, which will stay UNKNOWN.
