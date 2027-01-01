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

**How far to trust it.** Little: the same learned morning with another SUMO seed gives 24-393 lifts (`../../network/split_crossings/chance_N_s42.csv`), so a mean of five mornings is weak.
The verdict stays as declared; the within of seed 42 and the over of seed 7 may both be partly chance. The next comparison needs more runs and the answer "cannot tell".
The one follow-up the rule asks for (`D_s42`: new map, old trip ends) is running.

`mornings.csv`: every morning. `report.txt`: places and junctions.
