# Corridor: Bayanburd roundabout, L.Enebish avenue, Eh nyalhas junction (version 4.2s, NOT verified)

About 1.3 km of one avenue with three junctions. A **corridor** is a row of junctions on one road,
simulated together, so that a queue at one can block the next.

**Nothing here is checked against the real street.** No counts, no timings and no lane arrows are
known for these junctions. Do not quote its travel times as facts about Ulaanbaatar.

## Every version tried (base cycle, loaded arrival times; seed 42 unless said)

From version 4.3 on a step counts as passed only with three seeds (42, 43, 44). Older rows with one or two
seeds say what those seeds did, no more.

| version | what changed | outcome |
|---|---|---|
| 1 | the corridor as cut from the city map | LOCKS UP at second 870 (4 m weave at junction 1) |
| 2 | R1 join short pieces, R2 one loop list, R3 shifted side roads, R4 one left lane, R7 all red 0 s | LOCKS UP at second 1640 (Bayanburd, a circle of 42 cars) |
| 3 | R8 general loop rule instead of R2, R9 waiting spots at junction 1 | LOCKS UP: Bayanburd ring, first closed circle at second 2180, set off through the short connector at its south arm |
| 4 | Bayanburd and the split before junction 2 drawn by hand, trip ends moved off the short pieces | NOT PASSED: 25 % of the cars runs through; at 50 % the lock rule trips at the back of junction 1's left-turn queue (not the ring). 75 % and 100 % not run. New drawing fault at the slip south-west of the ring |
| 4.1 | the drawing repaired (roads no longer on top of each other); light plan L2 added as a map test | Lock rule names no place at 25 and 50 % (base plan) and at 50, 75, 100 % (L2), seed 42 only; no ring circle. NOT verified: overlaps and collisions remain, and above 50 % the cars do not fit. "Passes" is the lock rule ONLY: flow falls during these runs while cars wait |
| 4.2 | overlap repairs (step 1, **this is version 4.2**); also tried, and left switched off: no trip starts or ends on ring or short pieces (step 2) | Step 1: **LOCKS at 50 % with seed 44** (5 places, from second 3250), passes with seeds 42 and 43; passes at 25 %; overlaps 0, 1 and 3 at 25 % (seeds 42-44), 14-16 at 50 % (seeds 42, 43); flow still falls while cars wait. Step 2 was clearly worse. NOT verified |
| 4.3 | 3 mapped lanes plus waiting places at junction 2 | **REJECTED**: locks at 50 % with all three seeds (4.2: one of three). Not in the code; the corridor stays at 4.2 |
| 4.2s | one wrong speed corrected (100 to 60 km/h, see below). Replaces 4.2 because it corrects an error, not because of its result | 25 %: all 4,150 trips finish, no lock. 50 %: **locks with seeds 42 and 44**; 4.2 with the same trips locks with none. Overlaps remain at both loads. NOT verified |

## Version 4.2s and the open questions as scenarios (31 December 2026)

**SOFTWARE TEST, not traffic results. No simulation of single cars has taken an exam. Do not quote these numbers for the street.**
Rules and expectations were written before the runs: [PLAN.md](PLAN.md). Tool: `study.py`. All numbers: `results/`.

**What was wrong:** the map converter gives a road 100 km/h when the map has no speed limit. Six pieces here had that.
Our rule for "no limit on the map" is 60 km/h (ASSUMED). Five of the six were already slowed by the roundabout
rule, so only `134370583` really changes.

Same trips and same drivers in every column, seeds 42, 43, 44, half-second steps. The trips are cut a little differently
from the tables further down (times rounded to seconds, 8,299 trips at 50 %), so do not compare across tables.
"Lock" = the lock check names a place or a circle. Ranges are lowest to highest of the three seeds.

| 50 % of the trips | runs that lock | finished of 8,299 | minutes per trip | overlapping pairs |
|---|---|---|---|---|
| 4.2s (base: M1, no all-red, arrow first) | 2 of 3 | 4,968-6,905 | 16.6-20.8 | 9-14 |
| 4.2 (old speed) | 0 of 3 | 6,831-6,865 | 17.0-17.1 | 17-27 |
| M2 at the south merge | 1 of 3 | 4,444-7,353 | 13.6-23.0 | 15-24 |
| M3 at the south merge | 0 of 3 | 7,218-7,293 | 14.3-14.8 | 12-25 |
| 2 s of all-red | 1 of 3 | 6,714-6,846 | 17.0-17.7 | 14-16 |
| straight first at junction 1 | 3 of 3 | 3,933-5,539 | 18.8-26.2 | 9-11 |
| split2: side roads of junction 2 get green one after the other | 1 of 3 | 5,767-6,875 | 17.3-19.0 | 10-21 |

At 25 % every trip finishes in every run and nothing locks. Minutes per trip: base 3.7-3.8, old speed 3.6-4.1, M2 2.4-2.5,
M3 2.5, all-red 3.8, straight first 3.7-3.8.

**What depends on an unknown rule:**
- **Who goes first at the south merge: SENSITIVE.** Already at 25 %, where nothing locks, a trip takes about 2.5 minutes
  when the avenue need not give way (M2, M3) and 3.7 when it must (M1). This is the clearest result here. The real rule is UNKNOWN.
- 2 s of all-red: CANNOT TELL for every measurement that varies, at both loads.
- Arrow or straight first at junction 1: CANNOT TELL by our rule, because the base runs differ so much among themselves. All three
  runs lock with straight first. The arrow comes first in the 2023 report (VERIFIED for 2023), so it stays.
- Old or new speed: no difference in how many trips finish at 25 %; CANNOT TELL at 50 %, except for overlaps.

**What three seeds cannot do.** Version 4.2 locked with seed 44 in the older table and with no seed here, although only the
departure seconds differ slightly. At 50 % this drawing is on the edge, and small chances decide which run locks. A difference
of one or two locked runs between versions says little. This also weakens earlier choices made from three seeds.

**Why it locks** (`fronts.py`; seven locked runs, all with trouble at junction 2 or right behind it):

| runs | what the recording shows | kind of cause |
|---|---|---|
| base 42, M2 42, straight first 42 and 43 | a circle inside junction 2. The first circle always holds a **left-turner from a side road** that waits in the middle: three times from the south-east (10.5 m in), once from the north-west (8.9 m in). Avenue cars stop behind it, the lights change, and crossing cars block each other for good | our drawing and our ASSUMED light plan together; the simulator lets cars enter a junction they cannot leave |
| base 44, all-red 44, straight first 44 | no circle. The avenue behind junction 2, towards junction 1, is full back into junction 2 | queue from further on; cause UNKNOWN |

The older table of first circles pointed to the same south-east turn. Real left-turners may have their own arrow or a separate
green; the evidence file says UNKNOWN. No drawing repair is made.

**split2, run afterwards to test this explanation** (rule and expectation in PLAN.md): the side roads of junction 2 get green one after the other, so
their left-turners never face each other. Our expectation was only partly right. No first circle holds a left-turner any more, but seed 43 still locks:
six straight-ahead cars, from both roads, stand in a circle inside the junction, set off by an avenue car that could not leave in its green. Every
measurement is CANNOT TELL. So left-turners start some locks, but the deeper problem is that cars are inside junction 2 when the light changes.
That a real driver would do the same is not shown. split2 is not adopted.

The app already shows a locked run of this corridor (version 4.2, seed 44), so no second recording was made.

## Version 4.3: rules, expectations and the pass test, written before its runs

One drawing repair, both parts together. Same cars, trip ends, light plan and driver settings as 4.2.

| rule | what (all **ASSUMED** unless MAPPED) | switch |
|---|---|---|
| L1 mapped lane counts | `386643952#2`, `#3-AddedOnRampEdge`, `#3` and `1191585930#3-AddedOffRampEdge` get the **3 lanes OpenStreetMap maps** (MAPPED) instead of the converter's 4, whose extra lane only turned back. Which lane goes where is ASSUMED; the last of these pieces starts 1.6 m further left so that the lanes run straight on | `--without lanes` |
| W1 waiting places at junction 2 | as R9 at junction 1: a turning car stands clear of the paths it gives way to. **And**, where its lane also leads another way, at most **4.5 m** in, so that its back is still on the approach lane and the car behind waits instead of driving through it. No place further in is off the other way: the two paths are 0.00 to 1.50 m apart up to 13 m | `--without wait2` |

**Pass test (fixed now).** Base plan, 25 % and 50 % of the cars, seeds 42, 43, 44, each against the version 4.2
run with the same load and seed. All three must hold, otherwise the repair is dropped and no second variant is
tried: (1) the lock rule names no place in any run; (2) no run has more overlapping pairs than its 4.2 run;
(3) at each load the mean number of cars that got in is not below the 4.2 mean by more than the 4.2 spread
(highest minus lowest of the three seeds).

**Expectations:** the hits of a turner waiting on its own lane's way go; fewer cars stand in the middle of
junction 2 after their green; no car meets a turn-back lane. A turner now starts further back, so fewer may
turn in one green, and the number of cars that get in may drop. The lane change alone was tried in 4.2 and
failed on both seeds, so this can fail too.

## Result of version 4.3: REJECTED (seeds 42, 43, 44; SOFTWARE TEST, not traffic results)

| run | lock rule | overlapping pairs 4.2 / 4.3 | entered 4.2 / 4.3 (of 8,181 at 50 %) | waiting outside 4.3 | window finished 4.3 (of 2,048) |
|---|---|---|---|---|---|
| 25 %, seeds 42, 43, 44 | names no place | 0, 1, 3 / 0, 1, 0 | 4,102 / 4,102 each | 0 | 1,022 of 1,022 due |
| 50 %, seed 42 | **locks, 4 places** | 14 / 17 | 7,615 / 6,305 | 1,876 | 641 |
| 50 %, seed 43 | **locks, 4 places** | 16 / 5 | 7,732 / 6,974 | 1,207 | 1,223 |
| 50 %, seed 44 | **locks, 6 places** | 7 / 11 | 6,889 (locks too) / 6,473 | 1,708 | 739 |

The pass test fails on rule 1 (locks) and rule 2 (more overlaps with seeds 42 and 44). Rule 3 holds on paper
only: the floor is low because 4.2 itself locks with seed 44, and every seed got fewer cars in than in 4.2.

**Why it locks more** (read from these runs; the two rules were not tried apart this time):
- seed 42: the first front cars are a circle of six straight-ahead cars inside junction 2 (second 2790),
  each waiting for the next;
- seed 43: the first front car (second 4290, north-west road) waits behind a car that needs the left-turn lane
  of junction 2; that lane is full back from the junction, where a left-turner stands at its new place and
  straight cars stand in the middle;
- seed 44: the first front car (second 2930, south-east road) is queued behind full short pieces (5.6 and
  17 m) up to junction 2, where straight cars and a left-turner stand.

In short: cars stand in the middle of junction 2, and a turner near the stop line now holds everyone behind it.
The pieces before the junction are very short, so the queue reaches the long road, where cars that want the
other lane cannot get in. In seed 42 the queue of junction 1's left turn also stood back along one lane to junction 2.
The 3 lanes alone already locked in 4.2's trial, so either part may be enough.

**To repeat it** (the code is not kept):
1. Set 3 lanes on `386643952#2`, `386643952#3-AddedOnRampEdge`, `386643952#3` and
   `1191585930#3-AddedOffRampEdge`, and replace all turns of these roads and of the roads feeding them
   (lane to lane, 0 = rightmost): `386643952#0` to `#2` 0-0, 1-1, 2-2; `158516565` to `#2` 0-0; `#2` to
   `OnRamp` 0-0, 1-1, 2-2; `1517094896` to `OnRamp` 0-2; `OnRamp` to `#3` 0-0, 1-1, 2-2; `#3` to
   `386643952#4` 0-0, 1-1, 2-2 and to `81339376` 2-0; `1191585930#3` to `OffRamp` 0-0, 1-1, 2-2; `OffRamp` to
   `1528252073#0` 0-0, 1-1, 2-2 and to `1517094896` 2-0.
2. Draw `1191585930#3-AddedOffRampEdge` 1.6 m further left at its first node (`build.shift_road`, -1.6).
3. After the first build, move the waiting places of junctions 1 and 2 with the "Wall" rule (as R9), then set
   every junction 2 turn whose lane also leads another way to `contPos` = the smaller of that and 4.5 m;
   build again.

**First circles inside junction 2.** Its left turns have only a give-way green (no arrow). Taking the first
circle of every run that has one:

| map | runs | first circle holds a left-turner |
|---|---|---|
| 4.2 (with the merge scenarios below) | M1 seed 44, M2 seed 42, M3 seeds 43 and 44 | **4 of 4**: always the one from the south-east road, standing 10.5 m in |
| 3 lanes | 4.3 seeds 42 and 43; the lane trial of 4.2, seed 42 | 0 of 3: straight-ahead cars only |

That waiting place in 4.2 lies on the way of the avenue's straight cars (R9 moves such places at junction 1
only). So it looks like the start of the 4.2 locks. **Not tested**: no new drawing version is made now.

## Who goes first at the south merge: three scenarios (base 50 %, map 4.2)

Not known, so all three are **ASSUMED** and none is chosen (`--merge`). M1: the avenue gives way (the
converter's choice; also "give way to the right" without signs). M2: Их тойруу gives way (its road priority
set below the avenue's). M3: the two take turns. Only the order at that junction differs (tested).

**The map underneath locks in one of three seeds, so this only shows how much the unknown matters, not which
answer is right.**

| scenario, seed | places locked | entered of 8,181 | waiting outside | window finished of 2,048 | overlapping pairs | through the merge from the avenue | from Их тойруу |
|---|---|---|---|---|---|---|---|
| M1, 42 | 0 | 7,615 | 566 | 1,559 | 14 | 613 | 411 |
| M1, 43 | 0 | 7,732 | 449 | 1,604 | 16 | 651 | 410 |
| M1, 44 | 5 | 6,889 | 1,292 | 941 | 7 | 440 | 318 |
| M2, 42 | 5 | 7,201 | 980 | 1,280 | 23 | 742 | 348 |
| M2, 43 | 0 | 7,796 | 385 | 1,672 | 14 | 1,049 | 313 |
| M2, 44 | 0 | 7,901 | 280 | 1,745 | 15 | 1,037 | 340 |
| M3, 42 | 1 | 7,903 | 278 | 1,737 | 7 | 916 | 410 |
| M3, 43 | 3 | 7,265 | 916 | 1,360 | 22 | 721 | 388 |
| M3, 44 | 6 | 7,330 | 851 | 1,354 | 13 | 731 | 378 |

(Last two columns: cars, seconds 900-5400. A locked run passes fewer because everything stops.)

- **At the merge itself it matters a lot.** In the runs with no lock, the avenue passes 613-651 cars when it
  gives way (M1) and 1,037-1,049 when Их тойруу does (M2), and Их тойруу then passes 313-340 instead of 410.
- **For the corridor as a whole it is hidden by the seeds.** Cars in: M1 6,889-7,732, M2 7,201-7,901,
  M3 7,265-7,903. The ranges overlap.
- Locks: M1 1 of 3, M2 1 of 3, M3 3 of 3 (seed 42 at the turn-back lane, 43 and 44 starting in junction 2).

## Version 4.2: rules and expectations, written before its runs

Version 4.1 passed the lock rule (seed 42) but was slowly strangled (see its result below). Tracing each queue forward
(base 50 %) led to the south entry of the roundabout: not the ring itself, but the **merge one step before
it**. There the avenue and Ikh toiruu join (2 + 2 lanes into 2) and the converter had made the avenue, the
road that goes on, give way. OpenStreetMap holds no give-way sign there. In 15 minutes at the peak 88 cars
of the avenue got through, of 398 due to set out along it.

| rule | what (all **ASSUMED**) | switch |
|---|---|---|
| P1 both splits (3 lanes into slip 2 + avenue 3) | no lane leads into two lanes of the SAME road: cars from one lane on two paths hit each other. Lane 1 goes to avenue lane 0, lane 2 to lane 2; the middle avenue lane is reached by changing lane (it has no turn at junction 2). Replaces D4 | `--without split` |
| P2 two turns drawn straight (`587347974` to `1191585930#3`, `1527901564#0` to `198492224#0`) | the converter's S-bends ran 0.96 and 1.63 m apart; a car is 1.8 m wide | `--without paths` |

**Not switched on: cars taking turns at that merge** (now scenario `--merge M3`). A road that goes on gives
way there to a road that ends there, and it is the only such place on the map (tested). Who really goes first
is not known, so the converter's choice stays until someone has looked. With made-up traffic at the merge
alone (avenue always full, cars per hour):

| Ikh toiruu sends | avenue got through, converter's rule | avenue got through, taking turns | Ikh toiruu got through, taking turns |
|---|---|---|---|
| 300 | 820 | 2,392 | 300 |
| 600 | 264 | 2,024 | 600 |
| 900 | 144 | 1,116 | 888 |
| 1200 | 92 | 912 | 940 |

A short hand-drawn outline at the split `2084990198`, without the lane rule, was tried with made-up traffic
and did not stop the hits.

**The drawing and SUMO's give-way rule cost capacity at this merge, whoever goes first.** The test behind
the table: MADE-UP traffic, not the model's demand. Only the merge of the version 4.1 map is used (routes end
just after it). The avenue is offered 2,400 cars an hour on 2 lanes, so it is always full; Ikh toiruu is
offered a fixed flow; SUMO's own driver settings except car size 4.8 x 1.8 m; 20 minutes, the last 15
counted; one seed (42); converter's rule (avenue waits). With Ikh toiruu at 600 an hour:

| what | avenue got through, cars per hour |
|---|---|
| junction as drawn (the avenue's path through it is 24 m, the roads meet at a flat angle) | 264 |
| the same with a 9 m junction (the lanes would then cover each other, so it was not used) | 552 |
| hand formula for two waiting lanes (`results.entry_capacity`, ASSUMED gaps) | 1,277 to 1,821 |

The formula is made for a roundabout entry with one stream to wait for, so it is only a rough yardstick here.
Driver settings were not changed.

**Expectations for the drawing repair (step 1), written before its runs:**
- base 25 %: no overlapping pair. Lock rule passes.
- base 50 %: far fewer overlapping pairs than 95 (the split west of the ring and the two pinches should go).
  The merge passes more of the avenue, so junction 2 and the two long entries choke less, but still queue:
  junction 1's left arrow stays 1.8 to 2.4 times over. More cars then reach the ring: queues at its other
  entries, or on Ikh toiruu (it now shares the merge), may grow.

**Step 2, its own step: where trips start and end** (**ASSUMED**; tried in place of E1 of version 4; now
switched OFF, `--ordinary-ends` switches it on). No trip may start or end on a ring piece or a piece under 30 m: it starts on the nearest
ordinary road that leads there, or drives on to the nearest one. Same car, same second, totals unchanged.

| trip end as planned | cars (whole hour, 100 %) | now |
|---|---|---|
| starts on slip `332726687#0` (4.8 m) | 906 | starts on Galdanboshgot street `1447107119`, enters the ring, leaves west into the slip |
| starts on `356298478` (20 m) | 126 | starts on the avenue piece before it |
| starts on side road `1546395017#0` (23 m) | 849 | starts one road earlier, `1528152090` |
| ends on ring piece `1527901564#0` | 553 | drives on to the end of `198492224#1` |
| ends on `24994381` (15 m) | 927 | drives on to the end of `1191585933#0` |

Expectation: **worse**, not better. 906 more cars go through the Galdanboshgot ring entry (already the
fullest one) and round the ring twice.

## Result of version 4.2 (SOFTWARE TEST, not traffic results)

Base light plan. Step 1 = drawing repair, trip ends as in 4.1. Step 2 = step 1 plus the new trip ends.

**Version 4.2 is step 1.** The step 2 rule was a poor rule and made things worse, so it is off unless asked for
(`--ordinary-ends`). The 906 cars that start on the 4.8 m slip, and the other trips of the step 2 table, are
artefacts of the frozen trips (they were made on the city map, with its short pieces). They are not to be
patched further here: the trips of the new city map are to replace them once that map is accepted.

| run | lock rule | roundabout circles | overlapping pairs | collisions SUMO reports | entered / scheduled | waiting outside at 5400 | window 2700-3600: finished / due |
|---|---|---|---|---|---|---|---|
| 4.1 base 25 %, seed 42 | pass | 0 | 5 | 1 | 4,102 / 4,102 | 0 | 1,022 / 1,022 |
| step 1 base 25 %, seed 42 | pass | 0 | 0 | 0 | 4,102 / 4,102 | 0 | 1,022 / 1,022 |
| step 1 base 25 %, seed 43 | pass | 0 | 1 | 1 | 4,102 / 4,102 | 0 | 1,022 / 1,022 |
| step 1 base 25 %, seed 44 | pass | 0 | 3 | 3 | 4,102 / 4,102 | 0 | 1,022 / 1,022 |
| step 2 base 25 %, seed 42 | pass | 0 | 9 | 1 | 4,102 / 4,102 | 0 | 1,022 / 1,022 |
| 4.1 base 50 %, seed 42 | pass | 0 | 95 | 54 | 7,697 / 8,181 | 484 | 1,606 / 2,048 |
| step 1 base 50 %, seed 42 | pass | 0 | 14 | 10 | 7,615 / 8,181 | 566 | 1,559 / 2,048 |
| step 1 base 50 %, seed 43 | pass | 0 | 16 | 8 | 7,732 / 8,181 | 449 | 1,604 / 2,048 |
| step 1 base 50 %, seed 44 | **LOCKS, 5 places** | 0 | 7 | 4 | 6,889 / 8,181 | 1,292 | 941 / 2,048 |
| step 2 base 50 %, seed 42 | pass | 0 | 30 | 8 | 7,121 / 8,181 | 1,060 | 1,289 / 2,048 |
| step 2 base 50 %, seed 43 | pass | 0 | 20 | 7 | 7,084 / 8,181 | 1,097 | 1,357 / 2,048 |

Lights and car accounting pass, no teleports. Overlaps still FAIL wherever the count is not 0.

**The drawing repair fixes overlaps, not the strangling.** With seeds 42 and 43 cars got in and finished about
as in 4.1. **With seed 44 the corridor locks**: first a circle inside junction 2: its first car stands from second 3250,
and the circle closes about second 3420 when its third car stops too.
**The new trip ends make it clearly worse**, as expected: the Galdanboshgot ring entry becomes the choke
(about 100 cars standing on it from second 2700; up to 450-600 cars waiting by the strangling check).

**Overlaps left at 50 %, step 1, seed 42 (14):**
- inside junction 2 (10): a left-turner from the south-east road waits in the middle right where its path
  leaves the straight path of the same lane, and the next car drives through its corner (5); cars left
  standing in the 33 m junction after their green ended, driven through by crossing cars (4); 1 more seen
  only by SUMO;
- lane changes on the 27 m exit piece west of the ring (3) and where `441122070#2` splits (1).

**Step 2 adds** touches at the fork of the slip south-west of the ring (8 of the 9 pairs at 25 %, 20 of 30 and
13 of 20 at 50 %): the slip now holds a queue and the drawn path bends about 50 degrees there, so stopped cars
clip corners, 0.1-0.2 m deep. The aim "no overlap at 25 %" was met with seed 42 only (seeds 43 and 44: 1 and
3 pairs).

**Where the hold-up comes from** (base 50 %, traced car by car from each queue to the first free road):
- The south entry of the ring: the ring itself is not the limit (very little ring traffic in front, nobody
  stands on the ring). The limit is the merge one step before it, where the avenue gives way to Ikh toiruu.
  With a queue always there (L2 100 %) it passed only **14-29 %** of what the hand formula gives for the
  measured Ikh toiruu flow. That is our drawing (a 24 m flat-angle crossing) and SUMO's give-way settings,
  and the converter's choice of who waits. Shortening the piece before it from 18 to 12 m changed nothing.
- That queue reaches back to junction 2, and cars then stand inside junction 2 and block the cross roads.
- Junction 1's left turn from the east is over-full by our own demand and ASSUMED light plan. A real street
  with these numbers would queue there too.
- Cars from junction 2 and junction 1 also meet a lane that only turns back (a U-turn no planned car
  takes), made by the converter's extra fourth lane. **A known fault, not repaired**: see below.

**Flow lost while cars wait** (the strangling check, 4.1 base 50 %, cars per 15 minutes, best level against a
later waiting period): avenue through the merge 144 to 54; `441122070#2` entry 124 to 62; Хувьсгалын зам entry
116 to 60.

**Tried and not kept**
- Three mapped lanes instead of the converter's four, to remove the turn-back trap: with both seeds it was
  **worse** (seed 42: 7,169 cars in and a circle of cars locked inside junction 2; seed 43: 7,361 in and a
  queue that never moved). The trap stays until junction 2 has waiting places drawn by hand.
- Cars taking turns at the merge (now `--merge M3`), one seed, with the trip ends of 4.1: 7,903 cars in and
  278 waiting, against 7,615 and 566 for step 1, but the lock rule tripped at the turn-back lane. Who goes
  first at that merge needs a look at the street.

## Version 4.1: rules and expectations, written before its runs

The version 4 runs showed roads drawn ON TOP of each other. Version 4.1 repairs the drawing and repeats
the same steps with the same light plan, so that only the drawing differs. Same cars, same seconds.

| rule | what (all **ASSUMED**) | switch |
|---|---|---|
| D1 slip south-west of the ring | `332726687#0` and `#1` drawn 4.5 m further from the avenue (smallest 0.5 m step that left 2.8 m between lane centres), fading out over the last 10 m; `1475201391` only starts at the moved fork. Their far ends stay. Version 4 had the slip on top of the avenue | with `--without ring` |
| D2 four other places | roads drawn on each other that the converter itself had made: `356298475` moved 3 m, `356298478` 1.5 m, `696495982` 2 m; the slip `587347973` is cut back where it joins (moving it made a bend of 4 m radius) | `--without shift` / `split` |
| D3 junction outlines | corners taken in order round the centre, arm by arm, and round the middle only where that would cross itself (and at the south ring entry, where arm by arm left a waiting car on the ring's lane); a ring piece that ARRIVES where a road enters is cut back like a joining road (entering cars stood on its end) | `--without ring` |
| D4 split west of the ring (`198492224#1`) | rule G6 again: each slip lane gets its own avenue lane (one lane fed both) | `--without split` |

**Three new tests over the whole map:** (1) no junction outline crosses itself; (2) no two roads have lane
centres closer than **2.8 m** outside a junction (**ASSUMED**: cars are 1.8 m wide, lanes 3.2 m); (3) no
stop line lies closer than a car width (1.8 m) to another road's way through the junction, so a waiting car
is not in the way. All fail on the version 4 map (6 outlines, 7 pairs of roads, 8 stop lines). Not tested:
two turn paths running close inside one junction (unchanged from version 4: `587347974` 0.96 m, ring exit
at the west 1.63 m).

The same 126 movements as version 4. Some roads got shorter because their junctions grew: ring pieces
`58269120#0` 58 to 48 m and `#2` 45 to 36 m, `356298483#0` 18 to 12 m, `332726687#1` 20 to 14 m,
`1475201391` 18 to 13 m, the slip `587347973` 31 to 23 m.

**A first run of 4.1 at 25 % and 50 % was thrown away.** My drawing code was wrong: it had moved the far end
of `1475201391` into the through lane, and had dropped the arm-by-arm order of the outline corners, which
pinched a turn at the ring's west exit. That run had 29 and 187 overlapping pairs; its lock rule passed both
times. The rules below were not changed after it.

### Light plan L2: a test of the MAP only

The real plan at junction 1 is unknown. We wrote above and in `corridor.py` that the green split never uses
our car numbers: that stays true for the **base** plan. **L2 breaks that on purpose.** It was introduced
AFTER seeing the version 4 result, and it is **fitted to our own model demand**. So it is **not evidence about
the real street and not a proposed improvement**; it only lets the map be tried without one starved arrow.
Same 135 s cycle, phases, lanes and yellow; green shared in proportion to the busiest lane flow of each phase
(textbook rule), all cars of the scenario, nothing hand-tuned, one plan for every step (`--l2`). It is never
combined with a changed number of lanes.

| green seconds | left arrow / avenue / side roads at junction 1 | avenue / side roads at junction 2 |
|---|---|---|
| base | 25 / 50 / 51 | 77 / 52 |
| L2 | 52 / 46 / 28 | 66 / 63 |

**Hand table: highest "wanted over can pass"** (above 1 = too much; range = headways 1.8 to 2.4 s):

| step | roundabout entries | lights, base | lights, L2 |
|---|---|---|---|
| 25 % | 0.18-0.53 | 0.90-1.20 (left arrow) | (not run) |
| 50 % | 0.54-1.13 | 1.81-2.42 (left arrow) | 0.87-1.16 (left arrow; two more approaches up to 1.11) |
| 75 % | 1.26-2.63 | 2.68-3.57 | 1.29-1.72 (left arrow; side roads 1.23-1.64) |
| 100 % | 1.87-5.34 | 3.49-4.66 | 1.68-2.24 |

**Expectations, written before the runs:**
- base 25 %: runs through, no ring circle. Overlaps fewer than 6 or about the same.
- base 50 %: the drawing changes no capacity at junction 1, so the lock rule will probably still trip at the
  left-turn queue. Overlaps far fewer than 241 (slip 172 and the split 25 should go; the 16 between the two
  turn paths inside junction 1 were not changed). No ring circle.
- L2 50 %: near the limit (left arrow 0.87-1.16). It may pass; a long queue would not surprise.
- L2 75 %: demand is above the hand table at the ring and at junction 1: expected to fail. It is run only if
  L2 50 % passes, and 100 % only if 75 % passes.
- "Pass" = the lock rule (`stuck.py`) names no place. The rule is not changed.

## Result of version 4.1 (one seed, 42; SOFTWARE TEST, not traffic results)

| plan, share of cars | lock rule | ring circles | overlapping pairs | collisions SUMO reports | entered / scheduled | waiting outside at 5400 | window 2700-3600: finished / due |
|---|---|---|---|---|---|---|---|
| v4 base 25 % | pass | 0 | 6 | 3 | 4,102 / 4,102 | 0 | 1,022 / 1,022 |
| v4 base 50 % | **FAIL** (1 place) | 0 | 241 | 35 | 7,779 / 8,181 | 402 | 1,627 / 2,048 |
| 4.1 base 25 % | pass | 0 | 5 | 1 | 4,102 / 4,102 | 0 | 1,022 / 1,022 |
| 4.1 base 50 % | pass | 0 | 95 | **54** | 7,697 / 8,181 | 484 | 1,606 / 2,048 |
| 4.1 L2 50 % | pass | 0 | 49 | 22 | 7,541 / 8,181 | 640 | 1,602 / 2,048 |
| 4.1 L2 75 % | pass | 0 | 68 | 28 | 9,897 / 12,281 | 2,384 | 1,911 / 3,101 |
| 4.1 L2 100 % | pass | 0 | 63 | 29 | 11,106 / 16,376 | 5,270 | 1,740 / 4,128 |

Lights and car accounting pass in all runs, no teleports. The overlap check FAILS in all of them, so every
run is overall **FAIL**.

**"Pass" above is the lock rule only, and flow falls during these runs.** The lock rule asks whether a queue
front stood for ever; it does not see slow strangling. At L2 100 % cars finishing per 5 minutes go from
600-670 (seconds 3000-3600) to 458, 391 and 425 at the end, with thousands still waiting outside. Part of any
late fall is just falling demand (it drops after second 3600). Counted at the bottleneck (cars per 15 minutes
of the avenue through the merge before the south ring entry, against cars due to set out along it):

| seconds | 0-900 | 900-1800 | 1800-2700 | 2700-3600 | 3600-4500 | 4500-5400 |
|---|---|---|---|---|---|---|
| 4.1 base 50 %: through | 108 | 130 | 132 | 88 | 119 | 157 |
| due | 172 | 238 | 367 | 398 | 229 | 116 |
| 4.1 L2 100 %: through | 141 | 89 | 63 | 49 | 70 | 110 |
| due | 361 | 514 | 747 | 789 | 413 | 228 |

**What the drawing repair did.** No overlaps are left where the slip lay on the avenue or where cars enter
the ring. **What it did not do:**
- Split west of the ring (`2084990198`, rule D4): **not repaired, and slightly worse.** Lane 1 now feeds two
  lanes over a 31 m junction as the converter drew it, and cars on the two paths hit each other: 35 of the
  54 collisions at base 50 % are there or on lane 1's paths (version 4: 25 at this node, mostly lane 0's).
  The other split of the same kind has a 10 m junction drawn by hand; this one does not yet.
- Turn paths running side by side inside junction 1 and at the ring's west exit still overlap.

**The base plan passing at 50 % is not proof that junction 1 copes.** The left arrow is still asked 1.8 to
2.4 times what it can pass. Version 4's failure was one car unable to change lane in that queue; this run had
long waits that ended (longest 490 s). One seed.

**L2 passing at 75 and 100 % does NOT mean the corridor carries these cars.** The hand table says it cannot
(1.3 to 2.7), and the run agrees: at 100 % only 11,106 of 16,376 cars got in, and 1,740 of 4,128 due in the
window finished. The lock rule only says that no queue front stood for ever.

**Recordings** (made from these runs): base 50 % and L2 100 %, each saying its share and light plan.

## Version 4: rules and expectations, written before its runs

R1, R3, R4, R7, R8 and R9 stay, except that `356298483#2` is no longer joined (it is part of the drawing).
No change to demand totals or signal timings.

| rule | what | switch |
|---|---|---|
| G1 the drawing (`bayanburd.py`) | road lines and lane counts from OpenStreetMap's own ways (**MAPPED**): ring 2 lanes; exit `198492224#0` 3 lanes (the converter had made 6); slip `332726687#0` 2 (had 3) | `--without ring` |
| G2 lane use on the ring (**ASSUMED**) | a car keeps its lane, and BOTH ring lanes may leave, each into its own side of the exit; so no car has to change lane on a 10 m ring piece. Three entering lanes merge into two (`1543026278`, `386644347#3`) | with G1 |
| G3 right of way (**ASSUMED**) | cars on the ring go first. An inner-lane car leaving crosses the outer lane: it gives way, waiting BEFORE the junction. (In short trial runs with the converter's waiting place inside the junction, 3 side hits in 3 seeds; with this one, 0) | with G1 |
| G4 speed (**ASSUMED**) | ring, entries into it and the pieces with no mapped limit: square root of (2.0 m/s2 x ring radius) = about 31 km/h (were 60 to 100 km/h). The map says 60 on the ring itself | with G1 |
| G5 junction outlines (**ASSUMED**) | a ring piece gives up 3 m at each end; a joining road is cut back until its lanes are clear of the others (its own other direction does not count), at most 35 % of a short road | with G1 |
| G6 split before junction 2 (**ASSUMED**) | each of the two slip lanes gets its own avenue lane (one lane fed both); junction 10 m each way (had made the avenue after it 9 m long, now 41 m); slip drawn 5.5 m further right. Lane counts unchanged. It was a conversion leftover: in OpenStreetMap that avenue piece is about 72 m long | `--without split` |
| E1 trip ends | a trip that STARTS on the slip `332726687#0` starts on the first normal road of its own way: 491 on `198492220`, 415 on `356298483#1`. A trip that ENDS on the ring drives on to the next exit: 553 on `198492224#0`. Same cars, same second. Both new start roads are short (22 and 14 m), so cars may wait outside there | `--without ends` |
| L load steps (**SOFTWARE TEST, not traffic results**) | one fixed random order of all corridor cars (seed 1); the first 25 / 50 / 75 / 100 % of it, so each step holds the one before. Only 100 % is the scenario | `--share 0.25` |

**Movements:** every road-to-road turn of the city map is still there. The only ones "gone" are those through
the three joined pieces (`1191585930#2`, `587347976#0`, `441122070#4`), replaced by the direct turn, as before.
Lane by lane one thing changed: the slip `332726687` is now fed by the leftmost lane of the exit only, so its
path does not cross the avenue's.

**Lights can be added later** at the three places where roads join the ring without redrawing (tested).

**Map look before the runs** (no simulation): `shortlanes.py` names 3 spots / 5 movements where a lane
change is needed on a road under 15 m, none at Bayanburd or the split's slip, and 0 cars make any of them
(v3: 5 spots, 8 movements). Still short, because the mapped pieces are short: `356298483#2` 2 m,
`332726687#0` 1 m, ring pieces 10 to 17 m. No car has to change lane on them.

**Roundabout hand table by load step** (same formula as version 3; the two south roads now merge into ONE
two-lane entry before the ring, so there are three entries, and each counts two lanes).

| entry: wanted over can-pass | 25 % | 50 % | 75 % | 100 % |
|---|---|---|---|---|
| Ikh toiruu, south arm (`356298483#2`) | 0.41-0.53 | 0.87-1.13 | 1.4-1.8 | 1.9-2.5 |
| Galdanboshgot street (`1447107119`) | 0.25-0.35 | 0.75-1.12 | 1.6-2.6 | 3.0-5.3 |
| Ikh toiruu (`1543026278`) | 0.18-0.25 | 0.54-0.83 | 1.3-2.2 | 2.5-4.7 |
| *junction 1, left arrow from the east (lights)* | *0.9-1.2* | *1.8-2.4* | *2.7-3.6* | *3.5-4.7* |

**Expectation per step** (written before the runs that count; see the note below). The committed junction
audit (`../../network/junction_load/README.md`) says Bayanburd is asked for 1.71 times what it can pass on
its generous reading (4.07 strict), so roughly 58 % (25 % strict) of the cars would fit if the loads scaled
evenly; junction 1: 1.13 (1.77), so about 88 % (56 %). The flow in front of an entry also falls with the
load, so the table above, worked out again at each step, is used for the expectation:

| step | roundabout | junction 1 | expected |
|---|---|---|---|
| 25 % | every entry fits on both readings (at most 0.53) | fits any reasonable light; our ASSUMED 25 s left arrow is already 0.9-1.2 full | no lock; a long left-turn queue at most |
| 50 % | fits on the generous values (at most 0.87); two entries just over on the strict ones (1.13) | fits a good light plan (audit: about 0.6 to 0.9); our left arrow 1.8-2.4 | no lock; queues at the south and north ring entries and the left turn |
| 75 % | all three entries over on both (1.3 to 2.6) | over our plan; audit: fits only on the generous reading | standing queues; a lock would not be a surprise |
| 100 % | all far over (1.9 to 5.3) | over | standing queues whatever the drawing |

A correct map must not lock at 25 % or 50 %.

**Note: one run was thrown away.** A first 25 % run was started on a drawing with a fault of ours: at the
corner where `198492223` (two directions drawn on one line) meets the south-east roads, the junction outline
ate 81 m of that road. Seen in the picture of the drawing; the run had already finished (no stuck cars,
8 overlaps). Fixed (rule G5: a road's own other direction does not count, with a length test), and all steps
are run again. No other rule changed.

**Lock rule:** unchanged from version 3 (`stuck.py`: at the end of the run the front car of a queue has not
moved for 405 s or longer). Run: seed 42, base cycle, each step. A lock at 25 or 50 % = map fault: trace
it and stop. No lock at 100 % = then seeds 43 and 44, the short cycle and the empty-road times.

## Result of version 4 (load steps, seed 42, base cycle): stopped at 50 %

**SOFTWARE TEST, not traffic results.** Only 100 % of the cars is the scenario, and 75 % and 100 % were
**not run**: by the rule above a lock at 50 % stops the steps. Seeds 43 and 44, the short cycle and the
empty-road times were not run either.

| | 25 % (4,150 cars) | 50 % (8,299 cars) |
|---|---|---|
| lock rule (`stuck.py`) | pass | **FAIL**, 1 place (front standing since second 4670) |
| closed circles of standing cars at the end | 0 | 0 |
| entered / finished by second 5400 | 4,102 / 4,085 | 7,779 / 6,659 |
| waiting outside at second 5400 | 0 | 402 |
| window 2700-3600: due / got in / finished | 1,022 / 1,022 / 1,022 | 2,048 / 1,988 / 1,627 |
| longest queue standing on one road | 48 cars | 164 cars (`-1528252074#0`, Хувьсгалын зам) |
| overlapping pairs | 6 | 241 |
| lights / car accounting / teleports | pass / pass / 0 | pass / pass / 0 |

(Cars entering after second 5400 are not in the run: 48 and 118. Blocked turns: inconclusive with one seed.)

**The ring did not lock**, which is what version 4 was about. Whether it holds at more cars is not known.

**What tripped the rule at 50 % (traced).** The car `v63398.1` turns left at junction 1, from the east into
С.Амарсанаагийн гудамж (`24994381`). The left arrow (**ASSUMED**: one lane, 25 s of 135) let 11 to 14 cars
through in **every** cycle until second 5400; it never stopped. But 672 an hour are wanted against about 333
(ratio 1.8-2.4, in the table before the run), so the queue reaches back over several road pieces to
`386643952#2`. There this one car stands at the end of its lane while cars changing lane take the room ahead
of it (seen for at least one). So: not a closed circle, not on the ring, and as far as the trace shows not
the drawing: too many left-turners for the arrow we assumed. It is still a lock by the rule written before
the run, and the rule was not changed. It was not tested whether the car gets away in a longer run.

**A new fault made by this drawing: the slip south-west of the ring.** Of the 241 overlapping pairs at 50 %,
172 are where `332726687` leaves the exit `198492224` (nodes `3398626970`, `13827045669` and the roads
beside them): the slip's lanes are drawn across the avenue's lanes and the two tiny junction outlines cross
each other, so cars pass through each other. Version 3's run listed no overlap at this place. Our side-by-side check of the drawing had already listed these
two roads 0.3 m apart before the runs, and we took it for an ordinary split: that was wrong. Likely repair,
**not made**: draw the slip further left at the split (the shift rule of R3). Also 19 pairs on the ring and
where roads join it, and 50 elsewhere (split `2084990198` 25, junction 1 16, others 9).
Also found afterwards: the outlines of 5 drawn junctions cross themselves (`13533679509`, `2086224555`,
`2086224559`, `2677043322`, `3398626970`); our tests did not look for that.

**Recording** (viewer): the 25 % run, with "25 % of the cars, software test" in the title and the first fact.

**Still short in the drawing** because the mapped pieces are short: `356298483#2` (2 m), `332726687#0`
(1 m), ring pieces of 10 to 17 m.

## Version 3: rules written before its run

R1, R3, R4, R5 and R7 (below) stay. No change to ring priority, lanes, demand totals or signal timings.

| repair | rule | switch |
|---|---|---|
| R8 general loops (replaces R2) | `../../network/working_v2/loops.py` on every corridor car's way, all places at once: a way that leaves a road and rejoins it, although the straight way of up to 200 m is no slower on an EMPTY road, goes straight. Truly quicker side ways stay. Same cars, same first road and entry second, same last road | `--without loops` |
| R9 waiting spots at junction 1 | the "Wall" rule of `../../network/junction_repair`: a waiting left-turning car stands back until it is clear of every path it gives way to. Three spots move (24.0 to 23.7 m, 21.7 to 7.9 m, 19.2 to 7.4 m into the junction). Light plan unchanged. Risk: from further back a left turner may find fewer gaps | `--without spot` |

Loops found in the corridor cars' ways (all are taken out; none is a real shortcut by the rule above):

| place (where the car gets back) | cars | what it is |
|---|---|---|
| 47.92543, 106.89694 | 1,334 | by two slip roads round junction 2's light |
| 47.92799, 106.90525 | 1,146 | the U-turn at the south arm of Bayanburd |
| 47.92485, 106.89407 | 880 | by two slip roads round junction 2's light, the other way |
| 47.92328, 106.88898 | 211 | the junction 1 slip loop of version 2 |
| 47.92359, 106.89833 and 47.92510, 106.89614 | 48 | 553 m driven instead of 57 m, and one more |

**Caution on junction 2:** the "no slower on an empty road" test does not count the red light. A real driver
might use those slip roads to avoid the light. With the rule, 2,200 more cars cross junction 2's stop lines
(wanted over can-pass on the avenue there: now 0.79-1.05 from the south-west, 0.63-0.84 from the north-east;
version 2: 0.40-0.54 and 0.37-0.49). Junction 1's numbers are the same as in version 2.

**Roundabout hand table (before the run).** Cars of the one hour of departures. "Right of way" = cars the
entry must give way to (read from the map's own give-way table). Capacity by the usual gap formula
`lanes x 3600/f x exp(-q x (g - f/2)/3600)` with gap `g` and follow-up `f` from 4.0/2.5 s to 5.0/3.2 s
(**ASSUMED**: text-book values from memory, for one circulating stream; the ring has two lanes).

| entry (road id) | lanes | wanted/h | right of way/h | can pass/h | wanted over can |
|---|---|---|---|---|---|
| Ikh toiruu, south arm (`356298483#1`) | 2 | 4,318 | 189 | 1,882-2,493 | 1.7-2.3 |
| Galdanboshgot street (`1447107119`) | 2 | 2,223 | 1,786 | 417-736 | 3.0-5.3 |
| Ikh toiruu (`1543026278`) | 2 | 1,389 | 2,159 | 293-554 | 2.5-4.7 |
| Laagan street (`32297473`) | 2 | 353 | 4,507 | 32-92 | 3.8-11 |

So **standing queues are expected at all four entries**, from the demand alone. The circulating numbers are
what the cars want; if entries are throttled, less will circulate. The entry from the south arm has almost
nothing in front of it, and Laagan street must give way to it: cars there may wait very long without any
map fault. The lock rule (below) is not changed for this; if it trips, the report says whether it is a
closed circle or a starved entry.

**Lock rule for version 3 (changed before its run).** The 600 s rule of versions 1 and 2 is replaced by the
shared check `../../checks/stuck.py`: the run is *locked* if, at its end, the front car of some queue has not
moved for 405 s or longer (3 cycles of 135 s; provisional, ASSUMED). A long wait that ended is only an alert.

Run order: seed 42, base cycle. If it does not lock: seeds 43 and 44, then the short cycle and the
empty-road times. If it does: stop and report the first cause.

**Map look before the run** (no simulation):
- `../../checks/shortlanes.py` names 5 spots where cars must change lane on a road under 15 m (the same on
  the version 2 and version 3 maps). After R8 **no car makes any of its 8 movements** (all 8 counted: 0 cars).
- The split before junction 2 (node `2496989353`, avenue > slip `427358482#0`): the map conversion made the
  junction about 40 m long (the road after it is left with 8.7 m), and one avenue lane leads to BOTH lanes
  of the slip. Inside it the two lanes are drawn about 2 m apart, and in the version 1 run cars for both slip
  lanes queued there as ONE line (7.3 m apart across the two lanes), while the other slip lane stood empty.
  In version 1 the line was caused by a jam further on. **Not repaired** (it would change lanes).

## Result of version 3 (seed 42, base cycle, loaded arrival times): it STILL LOCKS UP

**These numbers describe a fault, not Ulaanbaatar.** All repairs on, all red 0 s. Seeds 43 and 44, the short
cycle, the empty-road times and the other variants were **not run**.

| seed 42 | version 1 | version 2 | version 3 |
|---|---|---|---|
| first lock (second) | 870, junction 1 weave | 1640, Bayanburd | 2180, Bayanburd |
| cars entered / finished by second 5400 | 8,467 / 6,617 | 7,339 / 5,474 | 7,777 / 5,817 |
| waiting outside at second 5400 | 7,909 | 9,037 | 8,599 |
| window 2700-3600: due / got in / finished | 4,128 / 1,330 / 905 | 4,128 / 1,288 / 1,023 | 4,128 / 1,110 / 895 |
| overlapping pairs (SUMO's own list) | 795 (72) | 103 (28) | 24 (24) |

**Which way out was blocked first, and by what.** Not a light further on: at second 2180 the other two exits
(`58269091`, `262059430`) stood empty. It is the short connector at the south arm (`332726687#0`, 6 m, then
`1475201391`, 14 m, ONE lane), used both to LEAVE the ring (to `198492220`) and to go BACK INTO it
(to `356298483#1`), and giving way at its end to the traffic coming in from the avenue (`356298483#0`).
1. Already at second 1500 (where the closer look starts) two cars at a time wait on it for a gap.
2. From about second 1920 a car going back into the ring (`v87.1`, which starts its trip on the 6 m piece)
   stands at its end: the entry ahead is full. Cars behind it cannot leave, although their road is empty.
3. The line reaches back through `198492224#0` (its lane 5) onto the outer lane of the ring.
4. By second 2180 the ring is full: the outer lane waits for the connector, the connector waits for the ring,
   and inner-lane cars cannot get across to their exit. 38 cars form a closed circle; by the end 1,028 queue behind it.

So: a **map matter** (the connector) together with **the ring itself**. Whether the ring locks without the
connector has **not been tested**; by the hand table every entry asks for more than it can take.

The other four queue fronts that never move came later (junction 2 from the south-west and south-east, with
cars standing inside junction 2; a split near junction 1; the north slip road at junction 1) and were not
examined to their cause.

Checks: lights PASS, car accounting PASS, teleports 0; overlaps FAIL (24 pairs: 15 at the split before
junction 2, 4 at `2084990198`, 3 at `4389070541`, 2 on the ring); gridlock FAIL; stuck cars FAIL; blocked turns
INCONCLUSIVE (one seed). R9: no overlaps left at junction 1. Whether it starves the left turns there cannot
be judged in a locked run.

**Still conversion geometry in the corridor** (none checked on the street):
- the south arm connector above; 906 trips of the city scenario START on its 6 m piece, 415 go back into the
  ring through it, and 553 trips END on a ring piece;
- the ring: six pieces of 10-34 m; cars can leave it only from the outer lane;
- the exit `198492224#0`: 19 m long with 6 lanes, all fed by the one outer ring lane;
- short roads at the roundabout with 100 km/h (`32297473`, `356298483#0`, `#1`);
- the split before junction 2 (`2496989353`): a junction about 40 m long, one lane feeding both slip lanes;
- `1543026278`: its third lane leads nowhere;
- the splits `2084990198` and `4389070541`, where cars overlap.

## Rules fixed before the first run (all our own choices, so all ASSUMED)

| what | rule |
|---|---|
| roads | cut out of the frozen city map (`extract.py`); road names unchanged |
| junction 1 (Eh nyalhas) | light; phases: avenue left arrow, avenue straight and right, side roads (the order is a proposal in TCC 2023 p.34, so ASSUMED) |
| junction 2 (Tasgany ovoo) | light; phases: avenue, side roads; left turns give way |
| Bayanburd | no light; cars on the ring go first |
| left lane at junction 1 | where there is a left arrow, the leftmost lane (next to the middle of the road) is for left turns only |
| cycle | base 135 s = median of the current 06-10 cycles of two other junctions (130, 140; TCC 2022 p.42); short 100 s and long 140 s = shortest and longest cycle in those tables |
| green split | in proportion to the stop-line lanes each phase serves; yellow 3 s, all red 2 s |
| offset between the two lights | 0 s |
| demand | every trip of the frozen city scenario (one hour of departures), cut at the corridor boundary; totals unchanged |
| entry time | departure + LOADED travel time of the static city model up to the boundary (a model estimate). Variant: empty-road times (also a model estimate) |
| measured window | starts when 95% of cars could have reached the corridor plus one crossing, rounded up to 5 minutes; ends at second 3600, when departures end |
| run | seeds 42, 43, 44 (they change only how drivers differ); teleport off; 0.5 s steps |

The long cycle (140 s) is almost the same as the base (135 s): the published tables hold nothing longer.

## Version 2: declared repairs (written before any version 2 run)

Each repair changes the map or the routes and can be switched off on its own. The demand keeps the same
cars, the same entry road, the same exit road and the same entry second.

(In version 3, R2 is replaced by R8 above.)

| repair | rule | switch |
|---|---|---|
| R1 join short pieces | every road under 15 m between two points where roads only split or join is listed below. Joined: `587347976#0` (the 4 m weave) and any piece under 1 m that cars drive on (no car fits in it, so it is a left-over of the map conversion; 1 m ASSUMED). The others stay | `--without join` |
| R2 loop trips | trips that leave the avenue by slip `587347972` and come straight back by slip `587347973` stay on the avenue instead | `--without loops` |
| R3 drawing at merges | where two roads that meet at a point are drawn on top of each other (`587347974`, `427358482#0`), the side road is moved away with the shift rule of `../../network/junction_repair/repair.py` (full 30 m, then fading over 30 m), by the smallest step of 0.5 m that puts lane centres at least 2.8 m apart (3.2 m lane minus 0.4 m slack, ASSUMED). Then 0.7 m of `1191585930#2` is left, with a lane that leads nowhere: it is taken out as in R1, keeping its far end, and the step is measured again. Result: 5.5 m for `587347974`, 7 m for `427358482#0` | `--without shift` |
| R4 left lanes | base: ONE left-only lane per avenue approach (the least a left arrow means), the other two straight, the kerb lane also right. Green split rule unchanged | variant `--two-left-lanes` |
| R5 trip ends | base keeps the trips that end on the 15 m road `24994381`. A variant with better trip ends comes later, not yet run | none |
| R6 order of runs | seed 42, base cycle, first. If it locks: stop, find the first cause, report. If not: seeds 42, 43, 44, then the short cycle and the empty-road times | |
| R7 all red | base: 0 s (**REPORTED**: JICA 2022 p. 117 says UB sets no all red; general, not checked for these junctions). Cycles stay, so the freed seconds go to green. | `--all-red 2` |

**Short roads found (R1)**, lengths as built in version 1, roads with a light at one end left out:

| road | length | decision |
|---|---|---|
| `356298483#2` | 0.20 m | joined: no car fits |
| `441122070#4` | 0.32 m | joined: no car fits |
| `619579988` | 0.77 m | stays: no car uses it |
| `1517094896` | 3.68 m | stays: no car uses it |
| `587347976#0` | 3.98 m | joined: the weave |
| `81339376` | 4.24 m | stays: a crossover between the two directions, mapped as a road of its own (48 cars) |
| `332726687#0` | 6.23 m | stays: a car fits in it, part of a mapped road |
| `356298483#0`, `#1` | 10.6, 13.2 m | stay: a car fits, mapped road at the roundabout |
| `1527901564#0`, `#2` | 10.7, 10.6 m | stay: the same |
| `58269120#1` | 11.1 m | stays: the same |
| `1475201391` | 13.7 m | stays: the same |

**Lock rule** (ASSUMED threshold, written before the run): the run is *locked* if any car does not move for
600 s or longer (more than four light cycles). A long queue that still moves is a result, not a lock.

## Result of version 2 (seed 42, base cycle, loaded arrival times): it STILL LOCKS UP

**These numbers describe a fault, not Ulaanbaatar.** All repairs on, all red 0 s.

- **First cause:** the Bayanburd roundabout, second **1640**. 42 cars stand in one circle, each waiting for
  the next, and never move again: on the ring, out by `198492224#0`, then `332726687#0` > `1475201391` >
  `198492220` > `32297473` and back onto the ring. The cars on `198492220` are making the U-turn
  `198492220` > `32297473` (1,146 trips of the city scenario do; passed to the streets team). Whether the
  lock goes away without that U-turn has **not been tested**.
- It spreads back over junction 2 to junction 1. At second 5400, 1,459 cars had not moved for 10 minutes
  or more.
- So, by rule R6: **seeds 43 and 44, the short cycle, the empty-road times, `--two-left-lanes` and the
  switched-off repairs were not run.**

| seed 42 | version 1 | version 2 |
|---|---|---|
| first lock | second 870, the 4 m weave at junction 1 | second 1640, Bayanburd |
| cars entered / finished by second 5400 | 8,467 / 6,617 | 7,339 / 5,474 |
| waiting outside at second 5400 | 7,909 | 9,037 |
| window 2700-3600: due / got in / finished | 4,128 / 1,330 / 905 | 4,128 / 1,288 / 1,023 |
| overlapping pairs (of which in SUMO's collision list) | 795 (72) | 103 (28) |

Version 2 locks later and elsewhere, but it is **not better overall**: fewer cars got through the run.

**Overlaps left (103 pairs; the run is locked, so none of this is proof of anything):**
- 62 inside junction 1, 60 of them one pair of turns: the left turn from the north
  (`587347976#1` > `1191585930#1`) against straight on from the south (`441135502#0` > `587347975#0`). Both
  have green together, and the waiting left turner is drawn on the other path. This is the "waiting spot"
  fault of `../../network/junction_repair`. Not repaired (not one of the declared repairs).
- 16 and 6 at the split points `2496989353` and `2084990198` before junction 2, the rest in small groups.
- None at the places R1 and R3 repaired.

Checks: lights PASS, car accounting PASS, teleports 0; overlaps FAIL; gridlock FAIL (the ring above);
blocked turns INCONCLUSIVE (one seed).

With the repairs, what junction 1 can pass against what is wanted (ratio above 1 = too much): avenue from
the east, left 3.5-4.7, straight and right 1.2-1.6 (now with the 211 former loop trips); from the west,
straight and right 1.5-2.0. These stay: a queue is a result.

## Result of the first run (seed 42, base cycle, loaded arrival times): the corridor LOCKS UP

**These numbers describe a fault, not Ulaanbaatar.**

- Measured window: second 2700-3600 (08:45-09:00 on the ASSUMED clock). Of the 4128 cars due in it,
  1330 got in and 905 finished. At the end of the run (second 5400) 7909 cars still waited outside.
- **Where it starts:** second 870, north side of junction 1. Road `587347976#0` is 4 m long with
  3 lanes. Cars from the north must move left there to reach the junction, cars from a slip road must
  move right to reach the next slip road. Two cars side by side cannot swap lanes in 4 m, and with
  teleport off (no car is ever lifted away) they stand for ever.
- **Why cars do that:** 211 trips of the frozen scenario leave the avenue by one slip road and come
  straight back by the next, a loop no real driver would make.
- From there the queue spreads over both lights to the edges of the map.
- Also **795 pairs of cars overlap**, mostly where slip roads split off or join (`427358482#0`,
  `587347974`, node `6540676396`). The overlap check FAILS.
- Other checks: light conflicts PASS, car accounting PASS (no car lost), teleports 0, "gridlock rings"
  PASS (that check does not see this kind of lock), blocked turns INCONCLUSIVE (needs 3 seeds).
- **Not run yet:** seeds 43 and 44, the short and long cycle, the empty-road arrival times. They would
  only measure the same lock.

**Even without the lock, junction 1 could not carry this demand** (see `--table-only`; wanted cars per
hour against what can pass, ratio above 1 = too much): avenue from the east, left turn 3.6-4.9; avenue
from the west, straight 1.6-2.1. Two warnings about those:
- 782 of the 1293 left turners END on a 15 m road at the junction (the city model sends trips there).
- The left-only lane (our rule above) takes a third of the straight-on room from the west, where only
  37 cars an hour turn left.

We did not change demand, lanes or timings to cure any of this.

## Known omissions

- **13 local side streets that end on the avenue are left out** (the frozen scenario sends no trips on
  them). No pedestrians, no buses.
- Junction 2: the city map allows left turns from the avenue, the city model allows them too, yet no
  trip uses them. We have not found out why.
- The U-turn `198492220` > `32297473` at the roundabout's south arm (1,126 cars in the version 2 run) is
  taken out by R8 since version 3.
- A light on the south arm of junction 2 (in the city map) is beyond our boundary and not modelled.

## Run it

```
python3 extract.py BENCH/net.xml.gz          # only to cut the roads again (already done)
python3 run.py --bench BENCH --out OUT --table-only
python3 run.py --bench BENCH --out OUT --seeds 42 43 44 --checks --ubtrace OUT/corridor.ubtrace.json   # --ubtrace-from SECOND --ubtrace-seconds LENGTH pick another part
python3 run.py ... --without ring split ends   # switch repairs off (join loops shift spot ring split ends paths)
python3 run.py ... --merge M3                  # scenario: who goes first at the south merge (M1, M2, M3)
python3 run.py ... --ordinary-ends             # what-if: no trip starts or ends on ring or short pieces
python3 run.py ... --share 0.25              # SOFTWARE TEST with part of the cars
python3 run.py ... --two-left-lanes          # variant R4
python3 run.py ... --all-red 2               # variant R7
python3 -m pytest -q test_enebish.py         # needs no frozen files
```

`BENCH` = the folder with the frozen city files. One seed takes about half a minute (25 %) to 5 minutes (50 %) with the checks.

## The corridor is paused: which single fact would settle which point

No more drawing versions until there are facts from the street or the trips of the new city map. Most
valuable first:

| # | fact to find out | what it settles |
|---|---|---|
| 1 | Junction 2: is there a traffic light, and do left turns get their own arrow? (with green times if possible) | every lock that starts inside junction 2; today the light itself and its plan are ASSUMED |
| 2 | Junction 2: the lanes and arrows of each approach, and where a left-turner waits | whether turners block the car behind, and the waiting place that starts the 4.2 locks |
| 3 | Junction 1: how long the left arrow from the east is green in one cycle | whether that over-full left turn and its long queue are real or made by our assumed plan |
| 4 | South merge: who goes first, the avenue, Их тойруу or one car each | which of M1, M2, M3; the avenue's flow there differs by up to 1.7 times |
| 5 | The avenue between junction 2 and junction 1: 3 lanes (as mapped) or 4 | the lane that only turns back |

Not a street fact: the trips that start or end on very short pieces go away with the trips of the new city map.

**Note of 1 January 2027 (entrance check, [audit/entry_check](../../audit/entry_check/README.md)).** Step 2 ("made things worse") stays refused because of its overlaps. It says nothing about delay inside the corridor: 906 cars started on a 4.8 m road piece.
