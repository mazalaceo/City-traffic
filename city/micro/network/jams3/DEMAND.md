# Demand and service screens

VERIFIED counts: all 15 learned route files; each has 26,352 cars.
Counts below are min–max across five days in each family. They are planned
visits, not actual arrivals or hourly traffic counts. Every number is a SOFTWARE TEST.
All capacities are ASSUMED screening values, not measured maximum discharge.
The optimistic bound ignores conflicting cars, startup loss and blocked exits;
it maximises green within the actuated limits. Different lane maxima need not
be attainable together. Passing this screen does not prove adequate capacity.
G is priority green; g is permissive green (must yield). Their service rows
are labelled separately; the optimistic g bound assumes no conflicting cars.
The whole-morning ratio also allows 5,399 s of service, although cars arrive later.

## chingelt

| Incoming → outgoing | N_s42 visits | N_s7 visits | D_s42 visits | Service | Optimistic veh/h |
|---|---:|---:|---:|---|---:|
| -198680844#5~4 → -198680844#1 | 102–111 | 145–163 | 196–203 | yield | 3600.0 |
| -198680844#5~4 → -443496061#5 | 33–34 | 38–43 | 63–70 | yield | 1800.0 |
| -198680844#5~4 → 1428339672#1 | 85–92 | 88–99 | 168–178 | priority | 1800.0 |
| 1010694249~13 → -198680844#1 | 160–172 | 187–193 | 66–74 | priority | 1800.0 |
| 1010694249~13 → -443496061#5 | 493–499 | 450–461 | 309–312 | priority | 3600.0 |
| 1010694249~13 → 198680844#4 | 138–141 | 124–126 | 205–206 | yield | 1800.0 |
| 198680844#1~6 → -443496061#5 | 3–3 | 1–1 | 0–0 | yield | 1800.0 |
| 198680844#1~6 → 1428339672#1 | 35–38 | 27–31 | 59–62 | yield | 1800.0 |
| 198680844#1~6 → 198680844#4 | 44–47 | 35–37 | 92–94 | yield | 3600.0 |
| 443496061#4~16 → -198680844#1 | 25–27 | 29–30 | 1–1 | yield | 1800.0 |
| 443496061#4~16 → 1428339672#1 | 678–690 | 677–691 | 476–480 | priority | 3600.0 |
| 443496061#4~16 → 198680844#4 | 142–144 | 158–169 | 94–96 | priority | 1800.0 |

Yield-turn sensitivity (ASSUMED gaps in seconds: 4/2.5 and 5/3.2):

| Incoming → outgoing | Conflicting visits, range | Capacity 4/2.5, veh/h | Capacity 5/3.2, veh/h |
|---|---:|---:|---:|
| -198680844#5~4 → -198680844#1 | 1058–1523 | 859.17–1255.09 | 495.25–798.62 |
| -198680844#5~4 → -443496061#5 | 1085–1400 | 475.27–614.02 | 281.35–388.52 |
| 1010694249~13 → 198680844#4 | 476–691 | 841.32–996.49 | 576.66–712.33 |
| 198680844#1~6 → -443496061#5 | 309–499 | 978.69–1135.06 | 696.51–837.62 |
| 198680844#1~6 → 1428339672#1 | 1187–1459 | 452.81–565.39 | 264.67–350.21 |
| 198680844#1~6 → 198680844#4 | 1086–1497 | 877.76–1227.06 | 508.84–776.26 |
| 443496061#4~16 → -198680844#1 | 309–499 | 978.69–1135.06 | 696.51–837.62 |

## sambuu

| Incoming → outgoing | N_s42 visits | N_s7 visits | D_s42 visits | Service | Optimistic veh/h |
|---|---:|---:|---:|---|---:|
| -356298468 → -356298472 | 296–307 | 239–249 | 119–129 | G | 1497.6 |
| -356298468 → 81528745#0 | 13–15 | 13–13 | 1–1 | G | 1097.56 |
| 1553860617 → -356298468 | 269–284 | 209–216 | 102–107 | G | 2995.2 |
| 1553860617 → 134370583 | 10–12 | 6–8 | 1–1 | G | 1497.6 |
| 356298468 → 134370583 | 38–48 | 30–33 | 17–18 | g | 1022.73 |
| 356298468 → 356298474 | 277–291 | 198–218 | 246–283 | G | 2995.2 |
| 356298472 → 356298468 | 293–317 | 213–219 | 174–182 | G | 2045.45 |
| 356298476#1 → 356298468 | 22–23 | 14–29 | 85–118 | G | 1097.56 |
| 356298476#1 → 81528745#0 | 627–713 | 600–674 | 277–369 | G | 3292.68 |
| 81528773#4 → -356298468 | 36–40 | 43–48 | 18–23 | G | 1097.56 |
| 81528773#4 → 134370583 | 211–237 | 177–185 | 137–142 | G | 2195.12 |

Yield-turn sensitivity (ASSUMED gaps in seconds: 4/2.5 and 5/3.2):

| Incoming → outgoing | Conflicting visits, range | Capacity 4/2.5, veh/h | Capacity 5/3.2, veh/h |
|---|---:|---:|---:|

## zaluu

| Incoming → outgoing | N_s42 visits | N_s7 visits | D_s42 visits | Service | Optimistic veh/h |
|---|---:|---:|---:|---|---:|
| 134128746#0 → 134128746#1 | 200–250 | 135–159 | 174–182 | priority | 3600.0 |
| 134128746#0 → 159026667#3 | 66–71 | 51–52 | 27–34 | priority | 1800.0 |
| 134128746#1 → 58487153#6 | 173–219 | 114–136 | 146–155 | G | 1384.62 |
| 134128746#1 → 90810958#2 | 41–44 | 36–39 | 31–34 | G | 2769.23 |
| 159026667#1~1 → 159026667#2 | 77–86 | 46–51 | 87–111 | yield | 1800.0 |
| 159026667#1~1 → 226346896#2 | 70–87 | 47–51 | 26–29 | yield | 3600.0 |
| 159026667#2 → 134128746#1 | 12–14 | 15–17 | 5–5 | yield | 1800.0 |
| 159026667#2 → 159026667#3 | 96–105 | 61–66 | 88–112 | yield | 3600.0 |
| 226346896#1 → 159026667#2 | 31–33 | 30–31 | 6–6 | priority | 1800.0 |
| 226346896#1 → 226346896#2 | 197–206 | 161–187 | 166–185 | priority | 3600.0 |
| 58487153#4~1 → 226346896#1 | 96–99 | 96–112 | 66–80 | g | 1384.62 |
| 58487153#4~1 → 58487153#6 | 92–106 | 82–89 | 104–117 | G | 4153.85 |
| 90810958#0~2 → 226346896#1 | 134–140 | 95–106 | 104–112 | G | 1800.0 |
| 90810958#0~2 → 90810958#2 | 187–221 | 129–140 | 308–339 | G | 4153.85 |

Yield-turn sensitivity (ASSUMED gaps in seconds: 4/2.5 and 5/3.2):

| Incoming → outgoing | Conflicting visits, range | Capacity 4/2.5, veh/h | Capacity 5/3.2, veh/h |
|---|---:|---:|---:|
| 159026667#1~1 → 159026667#2 | 172–238 | 1199.25–1261.95 | 896.86–955.39 |
| 159026667#1~1 → 226346896#2 | 161–206 | 2458.56–2545.39 | 1849.62–1930.97 |
| 159026667#2 → 134128746#1 | 135–250 | 1188.17–1298.42 | 886.58–989.74 |
| 159026667#2 → 159026667#3 | 186–321 | 2249.06–2496.8 | 1655.95–1885.37 |

The gap screen sums distinct conflicting route turns from the response bits.
It assumes independent Poisson arrivals, releases equal arrivals and independent
lane service, all uncalibrated. Multi-lane conflicts and platoons break these assumptions.
Actual sustainable yield capacity is UNKNOWN. See the window discharge, link queries
and blocking chains before attributing a jam to demand alone.
