# Why the Zaisan area sometimes stood still (2 January 2027)

> **OUTDATED RULE, 2 January 2027.** The owner, who lives there, says that the one-way ring of 2023 was temporary: the east and north sides are two-way today, one lane each way; the sharp left turn at the bridge is illegal.
> Everything below that uses the one-way or widened ring is kept as history and must not be used for a map. Current work: `../ring_rules/`.
**SOFTWARE TEST.** No car-by-car simulation has passed an exam. (The exam in `city/results/exam.txt` is about the older model without single cars: routes median error 11 %, 10 of 10 in range; junctions 11 %, 5 of 6.) Nothing here is a statement about real traffic.

**Words.** *Lock-up*: cars wait for each other in a circle and never move again. *Seed*: number that fixes the random choices of one morning. *Frozen routes*: every morning uses the same learned routes.

## Result
300 mornings per case (seeds 8001-8300, written down before the runs), the corrected one-way ring, all 3,738 modelled trips, nobody removed:

| Case | Mornings with a lock-up | 95 % range | Mean delay per car (worst morning) |
|---|---|---|---|
| base | 7 of 300 | 1.1-4.7 % | 85 s (1,563 s) |
| A: 16 cars use the light instead of a sharp turn back | 8 of 300 | 1.4-5.2 % | 79 s (334 s) |
| B: two crossings 13 m apart drawn as one | 7 of 300 | 1.1-4.7 % | 105 s (1,564 s) |
| A and B | **0 of 300** | 0-1.3 % | 75 s (96 s) |

The prediction was: with A, lock-ups only start at the pair; with B, only at the slip lane. All 22 lock-ups did so (`evidence/lockups.csv`): base 6 pair + 1 slip lane, A 8 pair, B 7 slip lane. In 600 mornings with B none started at the pair (14 in 600 without), in 600 with A none at the slip lane (8 in 600 without).
One repair alone does not lower the number of lock-ups, because the other place still locks.

## The two places
1. **Pair on Ар Зайсан гудамж** (3166477699 and 10000000058348). MAPPED 13 m apart. Our drawing leaves 0.31 m of street between them. A car that leaves the main street and one that wants to enter it each keep their tail in the other's crossing. Repair `join_pair.py`: one crossing; all 12 ways through stay, everything else stays the same text.
2. **Slip lane at the south end of Zaisan bridge** (158818796 to 1709516939). 16 modelled cars take the lane that leads right, towards the bridge, then turn sharply left across both northbound lanes to go back south. OpenStreetMap neither allows nor bans this: **permission UNKNOWN**. Between the two crossings the drawing leaves 0.17-0.37 m. Question for a local person. Until it is answered the turn stays in the map: a ban must not be chosen because traffic then flows better.

## Service lane on the ring (crossing 13912743044)
Widening the ring (`widen_ring.py`) made a service lane beside it (OpenStreetMap ways 1526482271 and 1526482273, one-way) 15 m longer, so that it ended on the new ring lane. A waiting car there was "hit" by every passing car. `--keep 13912743044` keeps the crossing's old outline.
- Test 1, 20 new mornings: this kind of collision 38 to 0, all kinds 53 to 16. NOT ACCEPTED by its rule: another crossing rose from 0 to 3, the limit was 2.
- Test 2, 100 new mornings, new rule written before: 228 to 0, all kinds 334 to 89, no other crossing worse. NOT ACCEPTED: not every car finished in 1 morning without and 3 with it. These are the lock-ups explained above. No third rule was made for this repair alone.
- The diagnosis above used the map WITH this outline, in all four cases.

## What follows
- No map is accepted from this diagnosis. The next candidate (ring, outline, joined pair) needs its own rule and unused mornings.
- The full city map has 2,100 pairs of crossings with a piece under 5 m between them (1,218 under 1 m; 159 pairs are used by more than 100 modelled cars, 28 by more than 1,000). How many of them cause jams is UNKNOWN. Each needs the same check: no way through lost, nothing else changed.
- Collisions that remain (0.67 per morning in case A and B) are mostly at cluster_10000000057678_10000000057682 and 6371782304: open.

Rebuild: `widen_ring.py SOURCE CUT OUT WORK --keep 13912743044`, then `join_pair.py OUT 3166477699,10000000058348 zaisan_south_pair JOINED WORK`. Both gave exactly the tested maps again.
