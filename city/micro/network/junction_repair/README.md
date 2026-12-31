# Junction repair: the 11 places where simulated cars drive through each other

In the car-by-car simulation (SUMO), cars pass through each other about 640 times an hour. That is a
fault: real cars cannot. 85-90 % of it happens at 11 places. This folder finds out why and repairs what
can be repaired **on a copy** of the road network. The benchmark network is never edited.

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
- **MAPPED** = comes from OpenStreetMap. **ASSUMED** = our own choice or guess.

## Result (places 1-4)

Test: a copy of the streets within 600 m, the benchmark's own trips, 3 random seeds, one simulated hour,
no teleporting. "Overlaps" = the main recurring pair of movements, all 3 seeds added up.
The pass list was written down before the runs (ASSUMED limit: a pair is gone below 10 % of before).

| Place | Repair | Overlaps before -> after | Cars through the junction, per seed, before -> after | Verdict |
|---|---|---|---|---|
| 1 | SWall | 980 -> 0 | 2669/3083/3049 -> 3067/3062/3026 | **Accepted**, one turn to watch |
| 1 | S alone | 980 -> 0 | -> 3050/3077/2617 | Fails: a new small pair (4 events) |
| 2 | S | 263 -> 0 | 4372/4356/4424 -> 4442/4279/4316 | **Accepted** |
| 2 | W | 263 -> 48 | | Fails |
| 3 | W | 1035 -> 9 | 2129/4235/4273 -> 4117/2141/4202 | **Cannot tell**: junction still locks in 1 seed of 3 |
| 3 | J, JW, JWall | 1035 -> 0 | -> 3430-3580 every seed, no lock | Fails: a new pair (57, 49, 9 events) |
| 3 | Wall | 1035 -> 6 | -> 1231/1858/1355 | Fails: turns starved |
| 4 | S, W | cannot be measured | copy jams solid before and after | **Cannot tell** |

`accepted.json` holds the two accepted repairs (places 1 and 2).

**Checked again on two seeds nobody had used (45 and 46)**, counting every pair of cars SUMO itself lists as
colliding in the whole copy: place 1 went 341 / 347 -> 0 / 0, place 2 went 74 / 66 -> 2 / 3. So at place 2 a few
other pairs remain.

**Still wrong:** the stricter test in `../../checks/overlaps.py` also finds thousands of cars brushing sideways
*along* the roads, between junctions (place 1: 5364 / 5182 -> 2366 / 2423 pairs). The two directions of a wide
street are drawn too close for their whole length, and these repairs only move them near the junction. SUMO lets
cars on different roads ignore each other between junctions, so it should not change the traffic, but it looks wrong.

## The 11 places

**1. 47.90171, 106.89314 - Энгельсийн / Үйлдвэрийн / Дунд голын гудамж.** Light: a signal node is MAPPED;
timing is SUMO's guess. Cause: the two directions of Энгельсийн are drawn so close that lane centres are
0.76 m apart (need 3.2 m, ASSUMED lane width), so a waiting left-turner sits 0.7 m into the junction in the
path of the straight traffic from the south. Repair SWall: move the 6-lane side 2.5 m, then move three
waiting spots. Accepted. Watch: the side street's turn into Энгельсийн served 354 -> 307 cars in 3 runs
(-13 %). Unknown: whether the real street has a wide median, fewer lanes, or a left-turn arrow.

**2. 47.90479, 106.94354 - Хүннүгийн гудамж / Нийслэл хүрээ.** Light: signalled crossings MAPPED. Cause:
same kind, lane centres 1.08 m apart, so two opposite left turns cross through each other. Repair S: move one
side 2.2 m. One give-way rule between two opposite left turns disappears because the paths no longer touch.
Accepted.

**3. 47.92273, 106.87587 - Ард Аюушийн / Энэбишийн / Чингүнжавын / Өргөө.** Light: four signal nodes
MAPPED. Cause: two divided streets cross, which makes four corner points, but only three were joined. The
fourth (OSM node 3371333575) stayed a separate junction 21 m away, and a left-turner waits 38.5 m in, on the
oncoming lanes. It can then block them while waiting for them: the junction locks. Joining the fourth corner
(J) is clearly right on the map and stops the lock in all 3 seeds, but it records a new overlapping pair and
SUMO draws a different light plan, so the eastbound flow cannot be compared fairly. **Not accepted.** Next:
give the joined junction a checked light plan and test again.

**4. 47.91716, 106.91980 - Энх тайваны / Олимпийн / Их сургуулийн.** Light: two signal nodes MAPPED.
Cause: lane centres 2.25 and 2.46 m apart on both directions, and a waiting spot 9.8 m in. S clears it on the
drawing (spot 5.1 m), but the test copy jams solid with or without the repair (600 m and 900 m), so there is
no fair test. **Not accepted.**

**5. 47.92695, 106.94155 - a merge, no light mapped.** Not a waiting spot: two roads with 5 lanes together
are squeezed into 3 at one point, after a 0.2 m road piece left over from the map conversion. Candidate: join
the three map points there, or draw a give-way or a merge lane. Not tested. Needs a look at the street.

**6. 47.92881, 106.91428 - Их тойруу / Сүхбаатарын / Алтайн.** Light MAPPED. Candidate causes: directions
drawn 1.9 m apart, and waiting spots 7-8 m in on crossing paths. Candidate: S then Wall. Not tested.

**7. 47.89936, 106.90920 - 120 мянгатын уулзвар.** The project's signal list says CONFIRMED signal, but
our network has no light at this point (only at the node 41 m away). A missing light is the likely cause, with
a waiting spot 13 m in. Candidate: join both nodes and add the light. The light timing is unknown. Not tested.

**8. 47.91287, 106.85489 - Энх тайваны / Ажилчны / Москвагийн.** Light MAPPED. Wide junction; overlaps come
from a waiting car still there when the next light phase starts. Spots are only just too close (1.6 m,
limit 1.8 m ASSUMED). Candidate: Wall. Not tested.

**9. 47.89344, 106.87652 - Чингисийн / Ажилчны.** No light mapped. One waiting spot just too close (1.55 m).
Candidate: W. Not tested.

**10. 47.93454, 107.00597 - Шар хадны зам.** No light mapped. Two opposite waiting spots just too close
(1.6 m). Candidate: W. Not tested.

**11. 47.92894, 106.93544 - Их тойруу / Токиогийн / Дарь-Эхийн.** Light MAPPED. Directions drawn 2.06 m
apart and several waiting spots on crossing paths. Candidate: S then Wall. Not tested.

## How to use

```
python3 carriageway.py NET              # directions drawn on top of each other
python3 waiting.py NET NODE_ID          # waiting spots and whose path they are in
python3 compare.py NET_BEFORE NET_AFTER # everything that differs
python3 repair.py --bench BENCH.net.xml.gz --osm ub.osm.xml --out REPAIRED.net.xml.gz
python3 -m pytest tests -q
```

`repair.py` rebuilds the network from the map with the benchmark's own settings plus the patches in
`accepted.json`, and refuses to run if the rebuild without patches does not give the benchmark back.
Road names and movements do not change, so the benchmark's trips still drive on the repaired network.

## Limits

- The overlap watcher does not see two cars that only just touch far from their front bumpers (it looks
  7.5 m ahead).
- The test copies insert cars at their edges, so they queue differently from the city. Three seeds differ a
  lot at some places.
- No whole-city run has been made with the repairs.
- Lane width 3.2 m, the 30 m shift length and 30 m taper, car length 5 m and the 1.8 m clearance are ASSUMED.
