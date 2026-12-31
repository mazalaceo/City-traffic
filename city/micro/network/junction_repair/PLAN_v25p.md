# v25p SOFTWARE TEST plan before comparisons

ASSUMED throughout. Repeat the README rule on v25p. Expect fewer recurring
overlaps from S and W at 1, 2, 6, 8 and 10, incomplete clearance at 11.
Expect service or neighbour problems to prevent some acceptances. Expect locks
at the short links at 3, 4 and 12, a disputed merge at 5, changed behaviour
at 7 with the working light, and conflicts after the wait at 9.

* Keep complete nodes within 600 m of the mean of the listed node positions
  (include the fourth corner at 3), with incident streets to their far ends.
  Use all visits from the supplied routes, including one-road visits, original
  departure second for the one-hour tests. Boundary entries start at the road
  start at road speed. Keep original positions and speeds at true trip ends.
  Same trips and options in each pair, no lifts, 1 s steps. Use 42,43,44
  first. Freeze candidates before 49,50. Test the latter separately and
  check all five together too. Run the shared checks including all neighbours.
* Count SUMO collisions by unordered lane movement pair (including both
  parts of a split turn, road lane where outside). Recurring means present
  in at least two seeds. Require at most 10% of recurring events left at
  target, no new pair in two seeds anywhere, no increase in strict rectangle
  pair counts at target in any seed. Check the junction and approaches for
  stuck fronts, rings, starvation and lost service. No new locks, chokes or
  service failures at neighbours. A new fault is disqualifying whatever the
  throughput. Keep all service limits including minimum three seeds (judge
  all five as well as selection, show holdout counts separately). Flag drops
  over 10% from 30 or more, inspect blocked exits, report inconclusive checks
  as such. No acceptance on unresolved service, missing evidence, unsafe
  lights, changed trip lists, losses or teleports. Separate whole-copy
  checks from target and regression results. No adoption of hypothetical
  rules. Require exact preservation of roads, lanes, connections and
  signal plans for the combined drawing, including unrelated geometry.
* For uncertain rules use variants' three-seed rule per measurement.
  Strictly separated ranges give SENSITIVE, a single constant ROBUST,
  otherwise CANNOT TELL, also if incomplete. Expect a 10 s arrow at 1
  to change service, banning to force detours, no guarantee of zero
  overlaps or locks. Test the SWall drawing even if it fails here.
  Follow variants' 90-minute protocol with travel to the boundary for this
  separate question. Compare other alternatives on the hour copies.

## Open cases before their trials

ASSUMED. Same tests above. Do not adopt counterfactual rules. Compare service,
through, delay including outside, and locks across alternatives. Check exact
demand and preservation of local endpoints before running SUMO.

* 3. The fourth corner still splits the crossing. Try JL first. Fail at
  preflight if a trip ends on an absorbed link. Then try Wall on the existing
  layout, expecting less obstruction but possible short-link lock.
* 4. Short links force a lane choice. Try joining while keeping the existing
  light groups. Test both with and without the U-turn. Enforce MAPPED Peace
  left restrictions on this comparison. Expect less standing, but risk
  of new overlap or no local detour. Neither can be installed if it removes
  a road. If a join cannot preserve service, test permission by rerouting
  on the original drawing with fixed trip ends.
* 5. MAPPED five lanes into three. Test reversed priority and zipper beside
  present priority. Expect different service and possible loss on the feeder.
* 7. MAPPED signal now covers several points. Test timing sensitivity only,
  preserving the 132 s cycle and movement groups. Shift ten seconds between
  opposing pairs of stages in each direction. Expect a service tradeoff.
* 9. Neither current spot blocks its foes at rest. Check the long paths after
  release. Try separating their curves if they share ground. Expect residual
  conflicts where they actually cross.
* 12. A short loop can trap through traffic. Test the MAPPED west left ban
  with rerouting. Try the join with the documented 2022 plan and that same
  ban. Expect fewer local locks but uncertain north service and spillback
  from 4. Do not silently change a shared controller or drop a trip.
* 1. Retain the target, south junction, split connecting roads and the west
  loop where the fastest local detour runs. Expect this path to differ from
  the previous study. Fix all visits before the ban.

ASSUMED refinement before the place 9 trial. The 39.51 m section after
the 1.93 m wait crosses the two priority through paths. Keep both curves
fixed. Move this wait to the last clear quarter-metre before the first
conflict, reducing travel after release. Expect little or no change given
no SUMO event at the target in the first seed. No demonstrated repair
without a reproducible fault.

## Added after the first round, before its own runs: a test with fewer cars (diagnosis only)

What was found: at full traffic the unchanged copies lock too (26 of 27 cases in every seed, the 27th in 2 of 3). Compared with itself under
another seed, the unchanged drawing would fail "new neighbour lock" in 69 of 72 comparisons. So this test cannot tell a good drawing from
a bad one at that load. All verdicts of the first round stay as they are: nothing is accepted.

ASSUMED rule. Places 1, 2, 6, 8, 10, 11, same drawings. Keep a share of the visits, the same cars for both drawings, chosen by a fixed rule from
the car's name (nested: the 25 % are part of the 50 %). Shares tried: 75, 50, 25 %. The share for a place is the highest at which the
UNCHANGED drawing has no locked place in seeds 42, 43, 44. It is chosen before any repaired drawing is run at that share. If there is none, the
place cannot be judged. The same if the unchanged drawing shows no recurring overlap at that share: then there is no fault to
remove and a pass would be empty. Then the same judge.py, all its tests, seeds 42-44; seeds 49 and 50 only if they pass.
A pass here says: with traffic the copy can carry, this drawing removes the fault and does no harm. It does NOT say it
is accepted for full traffic. Whether that is enough to use it is for the owner and the adviser.
Expectation: 8 and 10 pass; 1, 2, 6 and 11 cannot be judged at 75 %, and place 6 keeps a residual at any share.
