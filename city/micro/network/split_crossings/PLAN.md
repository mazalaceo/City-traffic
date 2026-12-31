# Small crossings of divided roads that the map cuts in two (plan, written before any run)

**SOFTWARE TEST work. Nothing here says how a real street works.**

Words: a **divided road** has a separate roadway for each direction. A **piece** is a stretch of road between two junctions. **Netconvert** is SUMO's map builder.

## Why
At places 2 and 6 one such crossing caused every lock at a quarter of the traffic (`../junction_repair/RESULTS_v25p.md`). The map has two junctions with a piece of 0.2-0.6 m
between them; the centres lie 9.5 and 19 m apart. The length is not real: netconvert draws both junctions so wide that they touch. A car on the piece stands in both.

## Step 1: a list, no simulation
All pairs on v25p with: a piece under 5 m (ASSUMED: one car length) between them; both junctions on a main road (trunk to tertiary); the two main roadways run
in opposite directions; one per row, with place, names, distance of the centres, lights, number of planned cars over the piece, trips that begin or end on it, and evidence:
is the small street ONE mapped way (or joined ways) through both roadways, are there turn bans, does the frozen map have the same crossing. No evidence = UNKNOWN.
Other short pieces (small street to small street; end-to-end of main roads) are only counted.

## Step 2: three drawings for a pair WITHOUT a light
- **joined**: one junction.
- **room**: two junctions, drawn narrower so that the piece gets the length really free between the roadways (computed from mapped centre lines and lane
  widths, never invented). Only where that is at least 5 m; otherwise "no room".
- **closed**: the piece is taken out, cars turn right only. Trips are re-planned; none may be lost.
Pairs with a light at either end are listed and left alone: joining them would invent a light plan.

## Step 3: the same places, the same cars
Places 2 and 6, 25 % of the visits, seeds 42-46, against `same`. Rule as in `MEDIAN_PLAN.md`. If `joined` and `room` both have no lock, the choice between them does not
matter for locking and the less invented one is used: **room** where the free length is known, else **joined**. If they differ, the result is SENSITIVE and is
reported as such. No drawing is preferred because more cars get through.

## Step 4: the whole city, only after step 3
A copy of v25p with the chosen drawing at every pair without a light (none left out because of its result). Same trips, 30 %, seeds 42 and 7. The old
gate is unchanged: lifted cars at most 1.25 times the frozen map, both seeds. Also reported, without a limit: average delay, cars that do not finish.
Expectation: clearly fewer lifted cars than v25p (1,474 and 1,754 different cars; the frozen map 48 and 71), but the gate still FAILS, because about 70 % of the lifts are elsewhere.
