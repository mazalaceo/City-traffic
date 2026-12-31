# Why did lift counts change?

SOFTWARE TEST only. No exam has been passed. UNKNOWN on the street.

## Rules written before comparisons

ASSUMED. Count distinct vehicle IDs in each 30% sample. Verify schedules, totals
and coverage. Expect the two new runs to exceed 1.25 times control (the
provisional gate in working_v2). Group by place and overlapping waits with a
short allowance for successive 300 s lifts. Expect repeated lifts on split
roads. An earlier warning at the same place need not be the ultimate blockage.

ASSUMED route experiment, both 42 and 7. Expect more lifted cars on the new
map even with frozen routes. Use all cars, same schedule, 7200 s and the
original 300 s measurement. Expand frozen pieces in driving order, check
turns and ends. Keep any impossible trip on its supplied new path in both
new-map arms and report it separately. Require complete accounting, no
collisions and identical schedules. Call a direction consistent only if
strictly the same both times. A mixed path comparison cannot prove a pure
map effect. Also report the 1.25 gate. Do not tune the translation by results.

ASSUMED local experiments. Rank places by distinct cars across both new
samples. Use identical local schedules across versions, each at 42, 43,
44 without lifts. Record expectations for each edit below before simulation.
Measure long stops (over 300 consecutive seconds below 0.1 m/s, same place)
and check all runs with checks/run_checks.py. To credit a cause require the
target jam on the new cut in all seeds and absent in all frozen and restored
runs, only one sourced change, all demand retained, all shared checks passing
on the restoration and frozen control, no other fault introduced. Otherwise
leave the gap unexplained. Failures and incomplete evidence cannot pass.

ASSUMED translation detail before running SUMO. Keep same-name pieces missing
from old_to_new when present, contract absent internal pieces only between
reachable anchors, and permit up to 60 m of previously unmatched connectors
(shortest by length, following the working_v2 gate distance). Track these
approximations. Use the supplied new route if either end cannot be preserved
or a link still fails. No rerouting of the remaining frozen paths.

## Local rules before any cut simulation

ASSUMED. Use the seed 42 frozen load60 paths as fixed demand, all visits to
the incident roads, in all three driving seeds. Estimate entry by adding
time at the speed limit before each visit. Keep the original default
departure behaviour. Model all pieces of each incident road, with side arms
in place. End at the outer tips. The two priority junction cuts are separate.
On the eastbound road include the split and the next short forks.

ASSUMED expectations for each triple of frozen, new and one-edit runs.
The predeclared long-stop and check rule above applies to each seed.
The target includes the named incoming road, all its pieces and internal
lanes at their ends. Also report long stops anywhere in the cut.

* At 947444062 expect the 10 m final piece on -1528252074#0 to expose
  a queue to more junctions. Undo only the cut at 1730663205. Expect fewer
  long stops there but that the give-way may remain.
* Eastbound on 386644347#2 expect a queue on the right before the fork.
  Undo only the cut at 10206859667. Expect little change if the fork
  or a junction beyond the boundary holds it up.
* At 1707027285 expect the new arms and their turn rules to remain even
  when undoing the cut at 1730662489 on -1528252077#2. Expect little change.

VERIFIED source for each continuous through road is bench60. ASSUMED local
implementation joins the two pieces through the existing path, keeping
travel length, lane count and speed. Only the added junction and its
unused side stubs disappear. Retain every other split. Stop if any trip
uses a removed turn or a through lane cannot be matched. This tests
continuity at one point, without importing a whole frozen junction.
