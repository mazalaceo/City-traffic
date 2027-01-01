# Junction repair: the places where simulated cars drive through each other

**These are results on the frozen map. On the new map v25p none of the repairs is accepted yet: [RESULTS_v25p.md](RESULTS_v25p.md).**

In the car-by-car simulation (SUMO), cars pass through each other about 640 times an hour. That is a
fault: real cars cannot. 85-90 % of it happens at 11 places; a 12th place was added because cars get
stuck there. This folder finds out why and repairs what can be repaired **on a copy** of the road
network. The benchmark network is never edited.

**Read this first.** Every number here comes from small test copies of this microscopic model, which has
not been checked against reality at all. The city README's exam result is for a different (static) model
and says nothing about these numbers. Nothing here is a forecast.

## Words used

- **Waiting spot**: a turning car may drive a few metres into the junction and wait there for a gap. If
  that spot is drawn on somebody else's path, cars driving that path go through the waiting car.
- **Carriageway**: one direction of a street. If the two directions are drawn closer together than their
  lanes are wide, opposite lanes share the same ground.
- **Separate (S)**: move the wider direction sideways near the junction until lanes no longer share ground.
- **Waiting-spot move (W)**: move a waiting spot back so it is clear of paths that have green at the same
  time. **Wall** clears every path it gives way to. **SWall** is S then Wall.
- **Join (J)**: tell SUMO that several map points are one junction.
- **Seed**: the number that fixes SUMO's dice. Same seed, same run.
- **MAPPED** = comes from OpenStreetMap. **VERIFIED** = from an official document. **ASSUMED** = our guess.

## How a repair was judged (written down before the runs; every limit is ASSUMED)

A copy of the streets within 600 m, the benchmark's own trips, one simulated hour, no teleporting. A repair is
chosen on seeds 42, 43, 44 and must then also pass on seeds 47 and 48, which were not touched before.
It fails if: the recurring overlapping pairs stay above 10 %; a new overlapping pair appears in 2 or more
seeds; a car is left stuck inside the junction; or a turn gets no real service. Demand is never changed.

## Result

"Overlaps" = the recurring pairs, all seeds added up. "Cars through" = different cars that passed the junction
in an hour, lowest - highest of the seeds.

| Place | Repair | Overlaps before -> after | Cars through, before -> after | Seeds | Verdict |
|---|---|---|---|---|---|
| 1 | SWall | 980 -> 0 | 2671-3086 -> 3028-3070 | 42-44 | **Accepted** |
| 2 | S | 263 -> 0 (main pair) | 3803-3877 -> 3788-3889 | 42-44 | **Accepted**, a few other pairs remain |
| 6 | S | 1580 -> 0 | 4241-4574 -> 4393-4570 | five | **Accepted**, one turn lower |
| 8 | Wall | 65 -> 0 | 311-3749 -> 3860-3981 | five | **Accepted** |
| 10 | W | 23 -> 0 | 857 -> 857 | five | **Accepted** |
| 11 | SWall | 21 -> 0 | 2840-2959 -> 3002-3059 | five | **Accepted**, one turn lower |
| 7 | J + light | 341 -> 5 | 2080-2117 -> 1843-1977 | five | Passes the list, **not included**: invented light starves the main road |
| 12 | J, J + 2022 plan | stuck cars in 4 of 5 seeds -> none | 247-887 -> 1625-2101 | five | Passes the list, **not included**: service cannot be judged |
| 3 | J + same light | 1035 -> 0 | 2130-4303 -> 4197-4232 | 42-44 | Fails: one new pair (48 events) |
| 4 | J | stuck car in every seed -> none | 72-515 -> 2699-2887 | 42-44 | Fails: one new pair (2 events) |
| 5 | J, zipper | 28 -> 0 to 7 | | 42-44 | Fails |
| 9 | W | 69 -> 71 | | 42-44 | Fails: nothing changed |

The stricter rectangle test (`../../checks/overlaps.py`) was run at the junction for places 1, 2, 6, 7, 8, 10,
11 and 12: in every seed the repaired copy has no more pairs there than the copy as built (almost always none).

`accepted.json` holds the six accepted repairs (places 1, 2, 6, 8, 10, 11). They only move drawn lines and
waiting spots: no road, lane, turn or light changes.

Places 1 and 2 were also checked on seeds 45 and 46 by counting every pair SUMO lists as colliding in the
whole copy: place 1 went 341 / 347 -> 0 / 0, place 2 went 74 / 66 -> 2 / 3 (so **at place 2 the main pair is 0 and a
few other pairs remain, 2-3 per run**).

## The places

**1. 47.90171, 106.89314 - Энгельсийн / Үйлдвэрийн / Дунд голын гудамж.** Light: a signal node is MAPPED;
timing is SUMO's guess. Cause: the two directions of Энгельсийн are drawn so close that lane centres are
0.76 m apart (need 3.2 m, ASSUMED lane width), so a waiting left-turner sits 0.7 m into the junction in the
path of the straight traffic from the south. Repair SWall: move the 6-lane side 2.5 m, then move three
waiting spots. Tried: W (not enough), S (a new small pair), SWall (accepted), S2Wall (below). Unknown: whether
the real street has a wide median, fewer lanes, or a left-turn arrow.

**2. 47.90479, 106.94354 - Хүннүгийн гудамж / Нийслэл хүрээ.** Light: signalled crossings MAPPED. Cause:
lane centres 1.08 m apart, so two opposite left turns cross through each other. Repair S: move one side 2.2 m.
One give-way rule between two opposite left turns disappears because the paths no longer touch. Tried: S
(accepted), W (not enough), S2 (below).

**3. 47.92273, 106.87587 - Ард Аюушийн / Энэбишийн / Чингүнжавын / Өргөө.** Light: four signal nodes MAPPED.
Cause: two divided streets cross, which makes four corner points, but only three were joined. The fourth (OSM
node 3371333575) stayed a separate junction 21 m away; a left-turner waits 38.5 m in, on the oncoming lanes,
and the junction locks. Joining the fourth corner with the same light phases (JL) stops the lock in all seeds
and serves almost every car, but two opposite left turns that are never green together now brush each other 48
times: a car left waiting inside is driven through after the light changes. Not accepted by the written rule.
Moving its waiting spot back (JL1) or all spots (JLWall) brings the lock back in 1 seed of 3. An earlier
version of this file said the join halves the eastbound flow: **that was a fault in the counting program** and
is withdrawn. Tried: W, Wall, J, JW, JWall, JL, JLWall, JL1.

**4. 47.91716, 106.91980 - Энх тайваны / Олимпийн / Их сургуулийн.** Light MAPPED. The test copy jams, and the
jam starts **inside this junction**: the map draws it as two halves with road pieces 0.2 m long between them.
A car on such a piece cannot change to the only lane that leads on, so it stands for ever and the others queue
behind it. Joining all the points (J4, or J4L with the old light phases) removes the jam and serves at least 5
times as many cars. Still not accepted: J4 has a new pair (2 events) in the junction, and J4L has one (2 events)
at another light about 630 m away, which gets almost no traffic as long as this junction jams. Watch: the
U-turn on Peace Avenue gets only 0-4 of 55 cars in an hour (as built none; we do not know if this U-turn is
legal). Also tried: S, W (the copy jams either way), J4L plus waiting spots (no spot needs moving, so it is
the same as J4L).

**5. 47.92695, 106.94155 - a merge, no light mapped.** Two roads with 5 lanes together are squeezed into 3 at
one point, after a 0.2 m road piece. Zipper merging (Z, ASSUMED driver rule): overlaps 28 -> 7, not enough.
Joining the points (J5): no overlaps, but the turn from road 58487153 into 1010694239 drops from 520 to 206
cars. Join + zipper (J5Z): the merge jams. Not accepted. Needs a look at the street: how do the lanes merge?

**6. 47.92881, 106.91428 - Их тойруу / Сүхбаатарын / Алтайн.** Light MAPPED. Cause: the directions are drawn
1.9 m apart. Repair S: move one side 1.4 m. Watch: the turn 1543026280 -> 1543026282 served 421 -> 291 cars
(-31 %, five seeds added); SWall showed the same. Tried: S (accepted), SWall (also passed seeds 42-44).

**7. 47.89936, 106.90920 - 120 мянгатын уулзвар.** The project's signal list says CONFIRMED signal, but our
network has no light here. Joining the points and adding a light (J7a) takes the overlaps from 341 to 5 and the
side streets get served. **But the light plan is invented by SUMO (ASSUMED)**, and with it the main road gets
far less: cars from road 1447384947 go 4575 -> 1356 and from 480042784 5680 -> 3049 (five seeds added), and
fewer cars pass in total. A better number here also comes from an assumed plan. Not included: we need the real
light timing. J7b (also joining the north signal) could not be run: 1989 trips could not be driven.

**8. 47.91287, 106.85489 - Энх тайваны / Ажилчны / Москвагийн.** Light MAPPED. A waiting car is still there when
the next light phase starts. Repair Wall: move waiting spots back. Accepted; the copy no longer locks (as
built it locked in 1 seed of 5). W alone did not work.

**9. 47.89344, 106.87652 - Чингисийн / Ажилчны.** No light mapped. Moving the waiting spot 0.5 m (W) changed
nothing: the cars meet on the 40 m path after the spot. Cause not found. Not accepted.

**10. 47.93454, 107.00597 - Шар хадны зам.** No light mapped. Two opposite waiting spots just too close.
Repair W. Accepted.

**11. 47.92894, 106.93544 - Их тойруу / Токиогийн / Дарь-Эхийн.** Light MAPPED. Directions drawn 2.06 m apart
and waiting spots on crossing paths. Repair SWall. S alone did not work. Accepted. Watch: the turn
58475032 -> -159140161 served 234 -> 199 cars (-15 %, five seeds added).

**12. 47.91677, 106.91625 - Төв шуудан (Peace Avenue / Chinggis Avenue / Sukhbaatar).** The map draws one
junction as several points with two right-turn slip roads; cars get stuck in the loop they form. J12 joins
them; J12P also gives the joined light the published 06-10 plan of 2022 (phase lengths VERIFIED; 3 s yellow,
start time and road matching ASSUMED; see `../../pilot/central_post`). Both remove the stuck cars in all five
seeds and about double the cars through, or better. **The join is what helps**; the plan mostly moves service from
the north arm to the other arms, and the north arm stays low. The turn 1537180295 -> 1326469951 drops from 257 to
132 (J12) or 118 (J12P) cars, five seeds added. Overlaps in the whole copy are not lower (1-8 per run as built,
1-13 J12, 10-24 J12P), as far more cars get through. **Service cannot be judged**: the copy still jams from place
4, a few hundred metres east. Kept from the benchmark although it is not in the 2022 plan:
the left turn from the west (9 cars an hour), green with a give-way (ASSUMED). The join removes the slip roads,
so 670 west-to-east cars that looped through them now pass the light. `checks/signals.py` finds nothing wrong
with the light in the copy, J12 or J12P.

Variants tried per place: 1: 4, 2: 3, 3: 8, 4: 5, 5: 3, 6: 2, 7: 2, 8: 2, 9: 1, 10: 1, 11: 2, 12: 2.

## Separating the two directions along the whole road (S2, not accepted yet)

A stricter test (`../../checks/overlaps.py`) finds thousands of cars brushing sideways **along** the roads,
between junctions: the directions are too close for their whole length, and S only moves them near the
junction. SUMO lets cars on different roads ignore each other between junctions, so it changes little in the
traffic, but it looks wrong on screen. `stretch.py` measures this and proposes a sideways move of **both**
directions over the whole stretch.

- City-wide (benchmark): **12.2 km** of street in 76 stretches where the directions share ground, **1.8 km**
  where cars are visibly on top of each other. Bridges and tunnels are not counted as sharing ground.
- Test at places 1 and 2 (one seed): strict pairs on roads that are not lane changes fell from 2431 to 13
  (place 1) and 3681 to 38 (place 2).
- Not accepted: at place 1 one approach carried 17 % fewer cars (seeds 42-44); at place 2 a small new pair
  appeared (3 events).
- The cause at place 1 (approach 494966350): 443 cars an hour want to turn left, one lane leads there and the
  light (invented by SUMO, ASSUMED) lets about 38 through. The queue fills that lane in both copies. Sometimes a
  left-turner stops in the other lane to wait for a gap, and then that lane stops too. This happened in 2 of 9
  seeds with S2 and 0 of 9 without it: too few to say whether S2 causes it. The thing to fix is the left turn,
  not the drawing.

## Close carriageways, and lane counts

- `close_pairs.csv`: 59 places where a road into and a road out of a junction are drawn too close, at 51
  junctions, with the busyness rank from the static model and what the night runs recorded.
- `lane_questions.csv`: 44 roads where more than 3.2 m is missing between the directions. There the number
  of lanes on the map may be wrong. These are questions; **no lane is removed**.

Proposed rule (not applied):
1. Separate close directions along the whole stretch (`stretch.py`) city-wide as one change, then run the whole
   city to check it. It needs the chief engineer's approval.
2. Where more than 3.2 m is missing, ask about the lanes and the middle strip first.
3. Change waiting spots and joins only where overlaps or stuck cars were actually recorded, one place at a time,
   with the five-seed rule.

## Questions for the owner

1. Place 7 (47.89936, 106.90920): how long is each green, and which turns go together?
2. Place 4 (Peace Avenue at Olympic street, 47.91716, 106.91980): may a car coming along Peace Avenue make a
   U-turn there?
3. Central Post (47.91677, 106.91625): may you turn left from Peace Avenue coming from the west?
4. Place 5 (47.92695, 106.94155): how many lanes are there after the two roads meet, and who gives way?
5. Place 1 (47.90171, 106.89314): is there a wide middle strip on Энгельсийн, and a left-turn arrow?

## How to use

```
python3 carriageway.py NET              # directions drawn on top of each other (at junctions)
python3 stretch.py NET ub.osm.xml       # the same along whole roads
python3 waiting.py NET NODE_ID          # waiting spots and whose path they are in
python3 compare.py NET_BEFORE NET_AFTER # everything that differs
python3 repair.py --bench BENCH.net.xml.gz --osm ub.osm.xml --out REPAIRED.net.xml.gz
python3 -m pytest tests -q
```

`repair.py` rebuilds the network from the map with the given net's own settings plus the patches in
`accepted.json`, and refuses to run if the rebuild without patches does not give that net back. Road names
and movements do not change, so the trips still drive on the repaired network.

**What it needs from a newer map** (for example `../working_v2`): the converter's own output (`raw.net.xml.gz`,
with its settings in the header) and the map file it read (`working.osm.xml`), with every file named in those
settings still in place; and the junction ids in `accepted.json` unchanged. Run it on the raw net, before any
later renaming step.

Tried on `working_v2`'s raw map (the version of 06:32 UTC on 31 December): it builds and loads with no errors.
All six places are found. One difference: at place 11, three turns keep their old waiting spot, because the new
roads leave no clear spot there; so place 11 is only partly repaired on that map and needs a new test on it.

## Limits

- The joins (places 3, 4, 7, 12) are not handled by `repair.py`; only the accepted repairs are.
- The test copies insert cars at their edges, so they queue differently from the city, and some jam as built.
- Seeds differ a lot at some places. No whole-city simulation has been run with the repairs.
- Lane width 3.2 m, the 30 m shift length and 30 m taper, car length 5 m and the 1.8 m clearance are ASSUMED.

**Note of 1 January 2027 (entrance check, [audit/entry_check](../../audit/entry_check/README.md)).** The overlaps really disappear at places 1, 2, 6, 8, 10 and 11, but how many cars entered every five minutes was not recorded. Do not read these old acceptances as proof for the whole city.
