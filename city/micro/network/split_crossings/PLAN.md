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

## Step 4 changed, before any whole-city run of it (31 December 2026, 23:00 UTC)
Why. The list has 22 crossings, and with everybody on the planned quickest route they carry only 17 of 1,774 and 33 of 2,138 lifts: that test would show nothing. In the
learned mornings (`N_s42`, mornings 16-20 on v25p, seed 42) they carry 111 of 267 (`late_lifts.py`). The old gate with planned routes is not run for this change; it stays FAILED for v25p.

Runs. Mornings 16-20 of the learning runs with building trips: the very same cars, routes, start times and seeds, simulated again on three maps. Drivers do not learn further.
- `same`: v25p sent through netconvert, nothing changed. `joined` and `closed`: the drawing at every usable pair.
- Not used: the pair with a light; the three pairs at which netconvert crashes when joining; of two pairs that share a junction the one with fewer planned cars.
  The same pairs are used for `joined` and `closed`. `room` is left for later. The small outline difference at junction 6236477546 is accepted for `joined`.
- First check: morning 20 on the untouched map must repeat its 130 lifts exactly.
Seed 42 is for looking. The rule is applied to seed 42 and again to seed 7, whose mornings have not been simulated yet.

Rule (ASSUMED limits), all five mornings of a seed added up, against `same`: lifts at the used crossings fall by at least 80 %; lifts elsewhere are at most
1.25 times; cars that do not finish are not more. A drawing that meets this for both seeds is a CANDIDATE for the working map. If `joined` meets it and `closed` does not (or the
other way round) the answer is SENSITIVE to how the crossings are really used, which is UNKNOWN. Nothing is installed before the owner and the adviser have seen it.
Expectation: both meet it at the crossings; about a third fewer lifts in all; `closed` has slightly longer trips.

## Step 4, first attempt: not valid (1 January 2027, 00:10 UTC)
Seed 42 was run as written. The untouched morning repeated exactly (130). But `same` had 1,026 lifts in five mornings, the untouched map 267. Comparing the files: a plain
netconvert rebuild of the city also changes who goes first at 58 turns, 1,070 lane lengths and 174 junction outlines (`../working_v2/README.md` warns about it). So the three
maps are not v25p, and the run says nothing about v25p. Its numbers are kept (`learned_first_attempt.csv`) and are not used for a decision. The cuts of step 3 are
compared with a rebuilt copy of the same cut, and the cuts that were not rebuilt lock too; those results stay.

Two things before a second attempt, both on seed 42 only:
1. **Chance** (`chance.py`): mornings 16-20 on the untouched map with two other SUMO seeds each. If the lifts of identical mornings differ as much as the maps do, five
   mornings cannot decide, and the rule needs more runs; the limits stay.
2. **Patch**: the drawings are made by copying ONLY the crossing from the rebuilt map into the untouched file. Everything else must be identical in the file.
Seed 7 stays unused until both are done.

### Result of the chance test, and what follows (1 January 2027, 00:45 UTC)
Ten mornings with the same map, cars and routes and another SUMO seed: 24-393 lifts, mean 140; the five finished ones 14-130, mean 53. All 15: mean 111, standard deviation 105.
So the difference between 267 and 1,026 lifts in the first attempt may be chance, and five mornings cannot decide a limit such as 1.25 times.
The same test is run for the other three learning runs, seeds + 1000 and + 2000, for information. It does not change any verdict that was declared before.

## Step 4, second attempt: the rule (written 1 January 2027, 00:56 UTC, before its runs)
Maps: `untouched` (v25p as it is), `joined`, `closed` made by `patch.py` (16 pairs; nothing else in the file differs; the 17th is named in a roundabout record).
Runs: each of the mornings 16-20 with three SUMO seeds (the finished one, + 1000, + 2000) = 15 matched runs per map, same cars and routes. `untouched` exists already
(the learning run and `chance.py`). Seed 42 first, then seed 7.
The three limits are the same: lifts at the 16 crossings at most 20 % of `untouched`; lifts elsewhere at most 1.25 times; cars that do not finish at most as many.
New, because chance is large: for each limit the 90 % range is computed by drawing the 15 matched runs again at random 10,000 times (bootstrap).
**MET** if the whole range is inside the limit, **BROKEN** if the whole range is outside, otherwise **CANNOT TELL**. A drawing is a CANDIDATE only if all three are MET for both
seeds: harder than before, not easier. CANNOT TELL is reported as that.
Expectation: the crossings MET for both drawings; the other two mostly CANNOT TELL, because a few very bad mornings decide the sums.
