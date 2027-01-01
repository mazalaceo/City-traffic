# Learning test on the new map v25p: FAILED (1 January 2027)

**SOFTWARE TEST. No simulation of single cars has taken an exam; this says nothing about real traffic.**

A **lift** (teleport) is SUMO picking up a car that stood still for 300 s. Drivers learn for 20 mornings: some try a faster route each day.
Rule, written before the runs (`DECLARED.md`): mean lifts of mornings 16-20 on the new map (N, trips from buildings) at most 1.25 times the old map (F), for BOTH seeds.

| seed | old map: mornings 16-20 | mean | limit | new map: mornings 16-20 | mean | |
|---|---|---|---|---|---|---|
| 42 | 278, 12, 10, 35, 11 | 69.2 | 86.5 | 47, 16, 14, 60, 130 | 53.4 | within |
| 7 | 16, 150, 9, 18, 21 | 42.8 | 53.5 | 90, 131, 65, 27, 82 | **79.0** | **over** |

The extra condition is met: 20 complete mornings each, route search error known every morning (64 checked, mean 0-1.3 s).

Also seen, without a limit: trips on the new map take 14.0-14.2 minutes against 10.3-10.4 (many trips are longer); 73-77 cars per morning do not finish against 27-43; 20-24 % of the
drivers could still save time against 13-14 %: N has settled less. Lifts are spread over 29-33 places; on the old map one place (Самбуугийн / Их тойруу) has most of them.

## How far to trust it: the same mornings with other dice
Mornings 16-20 of every run were simulated again with two other SUMO seeds each (chosen beforehand; same map, cars and routes; no further learning). For information, done after
the verdict; files `../../network/split_crossings/chance_*.csv`.

| run | lifts per morning, lowest-highest of 15 | mean | median |
|---|---|---|---|
| old map, 42 / 7 | 10-278 / 9-150 | 39 / 43 | 15 / 21 |
| new map, 42 / 7 | 14-393 / 18-295 | 111 / 112 | 71 / 82 |

New map against old map: **2.8 times (90 % range 1.4-7.1) for seed 42, 2.6 times (1.6-4.3) for seed 7.** Both ranges lie above the limit of 1.25. So the "within" of seed 42 was luck,
and the FAIL is supported by more than seed 7. The ranges treat the 15 runs as independent, which is not quite true: three share each morning's routes.

## The follow-up runs D: new map, trips from main roads (rule in DECLARED.md, last addendum)
Mornings 16-20: seed 42: 8, 4, 28, 19, 14 lifts; seed 7: 10, 21, 14, 9, 5. With ten reruns each as above: 2-91 (mean 19, median 14) and 2-185 (mean 27, median 9).

| 15 runs per arm | seed 42: ratio (90 % range) | seed 7: ratio (90 % range) | by the rule |
|---|---|---|---|
| new map against old map, both with main-road trips | 0.50 (0.21-1.34) | 0.62 (0.19-1.40) | **cannot tell** (the whole range had to be at most 1.25) |
| building trips against main-road trips, both on the new map | 5.7 (2.9-12.0) | 4.2 (2.0-12.7) | **the building trips, on this map, are what lifts more cars** |

Extra check, added AFTER seeing the results and not part of the rule: three repeats of a morning are not fully independent, so here each morning counts once (its three runs added up). Building trips
have more than 1.25 times the lifts of main-road trips in 4 of 5 mornings (seed 42) and 5 of 5 (seed 7). The five mornings of a run follow each other, so they are not fully independent either.

What it does not show: that the map is right or accepted (the gate stays FAIL), or that main-road trips are more realistic: real trips start at buildings. WHY building trips lift more cars is a
separate question; `../../network/jams3/RESULTS.md` has the first answers.

`mornings.csv`: every morning. `report.txt`: places and junctions.
