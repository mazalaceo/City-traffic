# Why are more cars "lifted" on the new map than on the frozen one, with the same trips?

**SOFTWARE TEST. No simulation of single cars has taken an exam, so nothing here describes real traffic.** 31 December 2026.

"Lifted" means: SUMO removes a car that has stood still for 300 s and puts it back further along its route. We used the
number of lifted cars as a sign of artificial jams. Trips: 30 % (26,352 cars). Frozen map = bench60, new map = v25p.

> **Under correction, 1 January 2027.** 350 of the 26,352 trips (1.3 %) drove only their last road in both new-map runs. The third row of table 1 is now **203 / 203** cars
> lifted instead of 160 / 152. The "frozen routes" run and everything that uses it (table 2, places) is being run again. Until then read the numbers below as provisional.

## Plain summary

1. **The route choice is not the main reason.** When the cars on the new map drive the frozen map's routes, most or all of the extra
   lifted cars remain (table 1). About 4 % of the cars could not keep their old route (table in `translation.csv`).
2. **Two places hold most of the gap:** `947444062` and the avenue Энэбиш north-east of its junction with Хувьсгалын зам
   (`386644347#2`). Together 78 of 112 extra cars (seed 42) and 73 of 81 (seed 7). Both are close to the same traffic light.
3. **None of the three places we cut out jams by itself**, on either map, with any of three seeds (`local.csv`). So the small-street cuts
   there are not shown to be the cause. By the rule written beforehand the gap stays **unexplained**.
4. **The number of lifted cars is a poor yardstick for comparing two maps.** SUMO lifts only the first car of a lane. Most cars that
   stand for about 5 minutes are not first and are never counted, and the counted share differs between the maps, in both seeds (table 2).
5. **Averaged over the city, the new map does not delay these trips more** (table 1), although it fails the limit on lifted cars.

What does NOT follow: that the new map is right, or that it passes. The limit was fixed beforehand, so **the result stays FAIL**. With
trips that start and end at buildings the new map is far worse by every measure (delay 9.1-9.8 minutes, about 1,120-1,190 cars unfinished).

## Table 1: whole city, seeds 42 / 7

| run | cars lifted (limit 60 / 88) | delay per car, minutes | standing per car, minutes | route, km |
|---|---|---|---|---|
| frozen map, its own routes | 48 / 71 | 4.69 / 4.95 | 3.03 / 3.22 | 7.42 / 7.45 |
| new map, frozen routes | 116 / 166 | 3.78 / 3.92 | 2.39 / 2.52 | 7.34 / 7.38 |
| new map, routes planned on it | 160 / 152 | 4.27 / 4.16 | 2.82 / 2.70 | 7.28 / 7.31 |

Delay = time lost compared with driving at the wished speed. In all these runs at most 6 cars had not finished after two hours. A lifted car stops losing
time, which flatters a run with many lifts; but fewer than 1 % of the cars are lifted here.

## Table 2: within 900 m of the light, seconds 900-3600 (`area.py`, `stands.py`), seeds 42 / 7

| | frozen map | new map, frozen routes |
|---|---|---|
| stood about 5 minutes (295 s or more) | 257 / 74 | 146 / 388 |
| of these, first in their lane | 29 / 10 (11 % / 14 %) | 30 / 92 (21 % / 24 %) |
| cars standing at one moment, mean | 342 / 312 | 291 / 340 |

Proof that only the first car counts: 221 stands of cars that were NOT first lasted more than 310 s, the longest 830 s, without a lift. For first
cars there were 6 (pictures every 5 s; a car can also become first late).

Which map has more long stands near this light depends on the seed. The queue on `386644347#2` has about the same number of cars on both maps,
but on the new map more of them stand in one spot for over two minutes: 50 to 172 and 27 to 164. Why is not known.

## Explanations that were tested and failed

- **"A road cut into pieces has more first cars, so more are lifted."** A made-up road with the same queue (`lift_measure.py`) shows almost
  no effect: 0 or 1 lifted car whether it is cut 0 or 9 times, with or without side streets.
- **"The junctions are drawn badly."** Cut out alone, they do not jam. Their turns and lanes are the same on both maps, apart from small streets
  joined at `1707027285` (`differences.csv`).

## What we propose (for the owner and the adviser, nothing is changed yet)

For the next comparison of maps, fix beforehand a measure that does not depend on how roads are cut: cars standing 300 s **anywhere**, delay
per car, and cars not finished. Keep the count of lifted cars next to it. This would be a new rule for new runs, not a second chance for old ones.

The learning study also compares lifted cars between the two maps. Its rule stays as declared; read its result with point 4 in mind.
