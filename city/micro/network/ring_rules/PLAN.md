# Zaisan ring, corrected road rules: plan written before the traffic runs (2 January 2027)
**SOFTWARE TEST.** No car-by-car simulation has passed an exam. The exam in `city/results/exam.txt` covers only the older model without single cars.

**The rule of this study: no result can choose a road rule.** Rules come from the street. These runs only show what the corrected rules do in the software.

| Place | Rule | Source |
|---|---|---|
| Sharp left at the south end of Zaisan bridge (`158818796#0` to `-1136910766#1`) | illegal, removed | owner, 2 January 2027 |
| East side of the ring (Зайсангийн гудамж) | two-way, one lane each way | owner, 2 January 2027 |
| North side (Дүнжингаравын гудамж) | two-way, one lane each way | owner, 2 January 2027 |
| South side | **UNKNOWN** | not confirmed |
| West side (Зайсангийн гудамж, from the bridge to the south) | **UNKNOWN** | not covered by the owner's answer |
| Left turn from the bridge into the north side | **UNKNOWN**; stays open as in the old map | banned in 2023 because the north side was one-way; that reason is gone |

OpenStreetMap disagrees: it still marks all four sides one-way by day, last edited in June and October 2026. An edit is not proof that somebody read the signs. The owner's local knowledge goes first; a photo of the signs would settle it.
ASSUMED: the south side ends at the bend (crossing 749322869). ASSUMED in the one-way cases: the directions of 2023 (west side to the south, south side to the east) and the lanes as drawn.

**Five maps, same 3,738 modelled trips, same seeds:** `old` (the map before today), `both2` (left turn closed, all sides two-way), `west1`, `south1`, `ring1` (west, south, or both one-way). None of the last four is "the right one".
Area cut 200 m north of the bridge: ASSUMED that nothing further north holds cars up, so it cannot show queues coming back from the city.
**Runs:** ten learning mornings per map (seed 42), then 100 mornings with seeds 30001-30100, never used before. Nobody is removed from the road.
**Reported for every map:** mornings in which not all cars finish (95 % range), delay per car (mean with range, median), waiting to enter, collisions by place.

**Expected** (written before the runs): the old map locks up in most mornings, as on 2 January (6 of 20 cleared). Closing one rare turn will not repair that. The cases with one-way sides will look better.
If so, that is NOT a reason to prefer them. It means that the two-way map has a drawing or behaviour fault still to be found, or that the modelled demand is too high there.
**Next step after the runs:** find where the lock-ups of `both2` start. Repairs must be justified by the shape of the street alone.

## Added 2 January 2027, 17:10 UTC, before the run: case `noslip`
What we saw first: all 5 locked mornings of `both2` (30038, 30050, 30056, 30074, 30095) start at the same place with the same move: a car going
south passes the lights at the bridge, then wants to turn LEFT into the short slip road 7 m later (`1526814848#0` -> `1513454028#0`). It waits for a
gap, the car behind it blocks the lights, and the cars that should give it the gap stand behind the lights.
- Case `noslip` = `both2` with this one turn closed. Same trips, same 10 learning mornings, same 100 mornings.
- It answers one question: is this turn THE cause of the locks that are left? Expected if yes: 0 or very few locked mornings.
- It does NOT answer whether the turn is legal. That is UNKNOWN and goes to the owner. If it is legal today, the turn stays and the repair must be in
  the drawing of the crossing (two crossings 15 m apart), never by closing it. `noslip` is not used as the map before that answer.
