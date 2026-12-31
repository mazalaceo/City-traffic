# What the alternatives showed (2026-12-31)

**ASSUMED · SOFTWARE TEST · unvalidated.** No car-by-car simulation has passed an exam. (The separate city model passed its
own two: routes 11 %, junctions 11 %; `city/results/exam.txt`. That says nothing about the numbers here.) The trips come
from the calibrated scenario of 87,841 trips an hour (its 20 settings span 71,049 to 112,736), which nobody measured.
Every number below was run twice, first by the tool's builder and then by the reviewer: the tables agree digit for digit.
**The shared checks do not pass on either drawing** (cars overlap inside junctions, some turns get too little green).

No alternative is preferred here. A rule is never chosen because traffic flows better with it; only evidence decides.

## Place 1 (47.90171, 106.89314; Нарны гүүр x Дунд голын гудамж, МИС junction): how does the left turn from the bridge work?
REPORTED (news, 2025-01-06): this turn is legal today; a planned ban was postponed. UNKNOWN: whether it has its own arrow, and the light times.
"Not allowed" is therefore the postponed plan, kept as a what-if, not a guess about today. The bridge approach is road 494966350.
Same 8,022 cars, 90 minutes, seeds 42, 43, 44. The range is over the seeds.

| | turns left with the oncoming cars (gives way) | own arrow, 10 s | not allowed |
|---|---|---|---|
| cars through from that road | 1,120 - 1,140 | 962 - 972 | 1,408 |
| of these, turning left | 229 - 245 | 151 - 158 | 0 |
| cars still waiting outside at the end | 829 - 846 | 984 - 1,001 | 611 - 625 |
| mean minutes per car, waiting outside included | 11.0 - 11.2 | 12.9 - 13.0 | 9.8 - 10.0 |
| locked for good | no | no | no |

- **SENSITIVE:** almost every number changes with the rule, so nothing about this junction can be concluded before we know if there is an arrow and how long it lasts.
- **Holds under all three:** no lock, and many cars cannot get in. That second point also depends on the trips, which are assumed.
- The arrow takes its 10 s from the shared green. Another split would give other numbers.
- With "not allowed", the 443 cars that wanted the turn drive to the junction south and turn round there, because this small test
  copy keeps their start and end fixed. In the whole city 51 of them would avoid the area. Whether the U-turn is allowed is UNKNOWN.

## Corridor, where the slip road joins the avenue (junction 13533679509): who gives way?
Pilot drawing 4.2 (six pieces still at a wrong 100 km/h), seeds 42, 43, 44.

| | avenue gives way (as drawn) | slip road gives way | take turns |
|---|---|---|---|
| 25 % of the trips: mean minutes per car | 4.3 - 4.5 | 2.9 | 3.0 - 3.1 |
| 25 %: cars through the junction | the same in all | the same | the same |
| 50 %: mean minutes per car | 18.3 - 24.4 | 15.7 - 16.5 | 16.0 - 16.3 |
| 50 %: locked | 2 of 3 seeds | 1 of 3 | 1 of 3 |

- **SENSITIVE:** the waiting time. **CANNOT TELL:** the locks. They appear under every rule, in some seeds,
  so changing who gives way at this one place does not remove them.
- To be repeated on the drawing with correct speeds.
