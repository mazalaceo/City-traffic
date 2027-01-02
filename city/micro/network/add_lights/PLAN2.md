# Round 2: a fairer rule, fixed 2 January 2027 before any round-2 run

SOFTWARE TEST. No simulation has passed an exam.

**Why a new rule.** Round 1 rejected a light when ONE of 20 runs showed a collision or overlap between two
movements that its matched no-light run did not show. I then applied that rule to two runs of the SAME map that
differ only in the random number. It "fails" there too: R16 98 %, R28 44 %, R40 100 %, R43 81 % of pairs
(`null_round1.py`, day 20). A rule that rejects an unchanged map says nothing about lights. Round 1 is therefore
read as CANNOT TELL, not as "all lights rejected". The round-1 files and its rule (PLAN.md) stay as they are.
This replaces a development screen. It does not touch an exam or its pass marks.

**What I had already seen** when writing this: all round-1 runs (day 20), also delays. So day 20 is not used again.

**New data.** Days 16, 17, 18, 19 of the four learned families (N_s42, N_s7, D_s42, D_s7): 16 mornings that no
light test has used. The four days of one family share their learning history, so they are not 16 independent cities.

**Places.** R16 and R43 only. R28 and R40 stay out because their place is not known, whatever the software says.

**Cases per morning** (same cars, same arrival times): `none` (no light, source random number), `none2` (no light,
random number + 1; the control), `rule` (left turns give way), `alternative` (left turns have their own stage).
The timing programmes are those of round 1, unchanged. All timings are ASSUMED; the real ones are UNKNOWN.

**Counted in every run**
- `collisions`: SUMO's own collision list, number of different car pairs.
- `overlaps`: different car pairs whose rectangles cover common ground (existing checker, lane-change clips left
  out), WITHOUT pairs that stand on two ordinary road lanes and point more than 150 degrees apart. Such a pair
  can only overlap because the map draws the two directions of one street on top of each other: a known drawing
  fault of this map, present with and without a light. These pairs are counted and reported apart as `stacked`.
- streams: the movement pairs of these overlaps and collisions.
- movements with a queue that never discharge.
- waiting to enter, delay on the road, lifts, cars that stand 300 s, unfinished cars. Reported, never decisive.

**A programme has a SHOWN FAULT if any of these holds** (one-sided, light worse than `none`):
1. collisions per morning: exact sign-flip test over the 16 mornings, p < 0.05 / 3;
2. overlaps per morning: the same test, p < 0.05 / 3;
3. one movement pair appears in more mornings with the light: exact McNemar test, Holm-corrected over all
   movement pairs seen, below 0.05 / 3;
4. a movement has a queue and no discharge in at least 4 mornings, and discharges in those mornings without light.
Otherwise the result is NO EXTRA FAULT SHOWN. That is not proof of safety: the smallest difference these 16 mornings
can show is calculated and printed beside it.

**Control.** `none2` against `none`, and `none` against `none2`, go through the same rule. If either gives SHOWN
FAULT for a place, the rule is not usable there and the place stays CANNOT TELL.

**What follows.** A place may enter an experimental map, labelled PROVISIONAL, if the control passes and `rule` has
NO EXTRA FAULT SHOWN. `rule` is the base programme because PLAN.md fixed it first, before any run; `alternative`
is a second version to show what depends on the unknown timing. Delay does not choose between them.
Nothing here says that the real crossing works like this.

**Expectation.** The control passes. `rule` at R16 shows no extra fault. R43: unsure. `alternative` gives longer
queues at both places, as in round 1.
