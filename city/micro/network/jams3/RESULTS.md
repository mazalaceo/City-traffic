# How the three jams begin

## Summary after review (1 January 2027)
1. **Чингэлтэйн өргөн чөлөө:** in all 30 mornings with building trips a car turning left from the side road finds no gap for 300 s. The turn exists and works for a single car. Whether a light,
   a sign or another rule helps these drivers in reality is UNKNOWN. Map unchanged: we need evidence, not a guess.
   Added 2 January 2027: reports make a light here highly probable. In a cut-out with an ASSUMED timing (left turns give way) nobody stands 300 s in 16 mornings; without a light 0 to 7 cars per morning do. The light is not in
   any map yet: our rule still shows a fault, which seems to come from the drawing (`../add_lights/`).
2. **Их тойруу at Самбуугийн, and at Залуучуудын:** cars queue INSIDE the junctions or arrive in a wrong lane they cannot leave. Added in the review: the roads between these junctions are
   0.2 m long in our map, but the junction centres (OpenStreetMap) are 23.3 m (Самбуугийн) and 20.7 and 9.8 m (Залуучуудын) apart. Our tools draw the junctions so large that they swallow
   the road between them. The old map has the same fault. So this is OUR CHOICE, not the street. Whether it CAUSES the jams is not shown.

3. **Better drawings tried** (`../short_links/`): no repair. Giving the road its length back leaves about 3 m one way at Самбуугийн and 1.8 m at Залуучуудын (ASSUMED outlines), too short for a car
   (7.5 m). One joined junction cannot keep today's lights and lanes. The cut-out tests repeat the city jams in only 3 and 2 of 15 runs, so they cannot judge a repair.
4. **The light at Самбуугийн is OUR CHOICE and part of the question** (`light_traps.py`, `inside_waits.py`, 1 January 2027).
   - First idea, NOT supported as the main cause: paths that get green at the first light but never at the same time at the second. They exist, but carry 23 of about 530 cars per morning over the middle road;
     the longest such wait belongs to a turn that no car makes.
   - What the recordings show: cars turning LEFT from Их тойруу (from the south-west) into Хувьсгалын зам (west; an earlier version of this text wrongly said Самбуугийн гудамж, which is the east side) wait for a gap in the middle of the junction. Their only green is shared with oncoming
     traffic; who misses it waits 64 s by the nominal program. They wait 60 s or more in all 3 bad recordings (2-3 cars) and in 1 of 3 good ones (2 cars). In the two recordings where the start of the waiting is
     visible (one bad, one good) such a car is the first. So this belongs to the jam, but is not enough to cause it. Six recordings; not a proof.
   - UNKNOWN: whether this left turn is allowed, has its own arrow, or where drivers wait. Do not change the light because traffic then flows better.

5. **A fourth place that jams now and then** (found 2 January 2027; now studied in [`../jam4/`](../jam4/RESULTS.md)): Энх тайваны өргөн чөлөө / Чингисийн өргөн чөлөө / Д.Сүхбаатарын гудамж (junctions `cluster_1270396026_2513512815`, `1241686844`).
   Cars are lifted there in 2 of 15 mornings of D_s42, 0 of 15 of D_s7, 3 of 15 of N_s42, 5 of 15 of N_s7 on map v25p, and in at least 1 of 20 on the old map (road numbers may differ there, so this can miss some): up to 25 cars in a morning.
   In three recorded jams the first stuck car drives round the light through two slip roads and stops in the small junction between standing cars. SUGGESTIVE, not proved; the other jams there may begin differently.

The recordings (24 MB) are not in the project; `replay.py` makes them again and proves that the lifts are identical. Checked in the review against map and logs: lengths, lanes, four first
lifts, 119 lifts in 30 mornings.

**Every result is a SOFTWARE TEST, not traffic in Ulaanbaatar. No simulation
here has passed an exam.** Observations below are VERIFIED against the supplied
logs, network files and local recordings. Interpretations are labelled ASSUMED;
street facts without evidence remain UNKNOWN. No map or capacity was changed.

For a beginner: Chingelt repeatedly leaves a side-road car waiting while other
traffic passes. Sambuu lets cars queue inside two very close junctions, where
they obstruct crossing paths. Zaluu has both that kind of yield queue and cars
arriving in a lane that cannot make their next turn. Each tested local
route works with one car. ASSUMED interpretation: interaction, lane
choice and timing remain candidates; a missing route was not observed in the
isolation trials.

VERIFIED scope: 45 full source mornings, 3 bad and 3 zero-lift recordings per
place, 15 distinct unchanged-map replays. Bad means at least 1 lift at Chingelt,
or at least 5 within 450 m at the other places; intermediate mornings stay
separate. These are ASSUMED selection rules fixed in [PLAN.md](PLAN.md).
Good means zero lifts in the full source morning, not zero waiting. Recorded
windows are 440 s, with complete route files and simulation from time zero.
The earliest failures on different family/days were selected, not a random
sample of failures. Learning days also share trips, so they are not independent
traffic observations.

| VERIFIED source mornings | Chingelt bad / good | Sambuu bad / good / intermediate | Zaluu bad / good |
|---|---:|---:|---:|
| N_s42 | 15 / 0 | 2 / 12 / 1 | 6 / 9 |
| N_s7 | 15 / 0 | 5 / 8 / 2 | 2 / 13 |
| D_s42 | 5 / 10 | 2 / 12 / 1 | 2 / 13 |

Lane-by-lane facts, controls and lengths: [MAP.md](MAP.md). Every turn's demand
and service assumptions: [DEMAND.md](DEMAND.md). Individual cars, first ordinary
stops, long stops, discharge and query chains: [WINDOWS.md](WINDOWS.md) and
[raw evidence](evidence/README.md). A first ordinary stop may clear normally;
it is not automatically the start of a jam. Onsets below are reconstructed
from continuous waiting time, with one-step uncertainty (1 s).

## 1. Chingelt: repeated yielding, not a missing route

**MAPPED (OpenStreetMap):** the main one-way roads have four lanes; the crossing
secondary way has four lanes total. **OUR CHOICE:** its two lanes per direction,
all generated turn paths and priority rules. The model has no light here;
actual signs, painted turn lanes and local control are UNKNOWN. The troublesome
approach is 265.75 m long, so this is not a 0.2 m connector failure.

**VERIFIED (`area_events.json`, `window_summary.json`):** all 30 N mornings lift
a car here; 119 of their 126 lift events are on `198680844#1~6_1`.

| Bad morning | First lifted car | Continuous stop begins | Lift |
|---|---|---:|---:|
| N_s7/chance1000_16 | v23362 | 614 | 914 |
| N_s7/chance2000_19 | v53224 | 635 | 935 |
| N_s7/chance1000_18 | v53224 | 639 | 939 |

The three first lifted cars want the left turn to `1428339672#1`. They stand
at the approach end without a close leader; sampled requested links report a
foe. Other movements keep passing. For example, at 665 s v23362 has no leader,
its requested yield link is closed at the link query's assumed approach speed,
and its vehicle foe query is empty. Therefore an individual blocking car cannot
be named from that query. The response bits identify the competing main-road
movements and opposing secondary-road through movements. This is consistent
with gap starvation (**ASSUMED interpretation**), not proof of a broken turn.

The three good controls are D_s42/chance1000_18, chance1000_19 and chance2000_16.
They also have long waits, but no local lifts over their full mornings. Their
demand differs: there are no zero-lift N controls to replay. Across five days,
the troublesome left turn wants 27–38 N visits versus 59–62 D visits. These
unmatched counts do not isolate the effect of minor-turn demand; competing
flow and arrival timing differ too. Actual sustainable yield capacity is UNKNOWN.

**Cheap tests:** all 48 isolated Chingelt trials passed, rejecting the simple
missing-path explanation. The optimistic shared-lane workload peaks at 0.2442;
the assumed gap screens also accommodate the planned movement totals. These
do not prove gross average overload and do not reject actual overload. A low
ratio to an optimistic upper bound is compatible with much lower actual service.
Whether the generated priority matches the street remains UNKNOWN; no extra
lane or additional green is proposed.

## 2. Sambuu: cars wait inside the junction group

**MAPPED (OpenStreetMap):** both named nodes have traffic-signal tags; source
lane counts are quoted in MAP.md. **OUR CHOICE:** both junctions share the
actuated controller `joinedS_1653176512_200778676`. Its nominal phase sum is
90 s, with variable greens; it is not two independent clocks. Both directions
of `356298468` have only 0.2 m outside the junctions, with two lanes each way.
Internal paths are much longer and can hold cars. The 0.2 m lengths are model
boundaries, not a claim that a real street segment is twenty centimetres long.

| Bad morning | First lifted car / location | Continuous stop begins | Lift |
|---|---|---:|---:|
| N_s7/chance1000_17 | v51592 / -356298468_1 | 665 | 965 |
| N_s7/chance2000_19 | v36173 / :1653176512_3_1 | 690 | 990 |
| N_s7/chance1000_20 | v47110 / :1653176512_3_0 | 743 | 1043 |

**VERIFIED (recordings):** on chance1000_17, v45757 stops inside southern
junction path `:200778676_3_1` at about 635 s for northern signal link 8.
v3284 queues behind it from about 641 s. At 690 s, v51592 has green on link 10
but reports the stopped v45757 as a response foe. v45757 eventually clears;
successive cars replace that obstruction and v51592 reaches a 300 s stop.
Thus the first lift is a later symptom of cars already waiting inside.

The other two first lifted cars are also inside the northern junction. Their
queries do **not** fully identify a direct blocker: v36173 at 740 s has no
queried leader or vehicle foe, despite a link reporting a foe. v47110 at 795 s
sees stationary v64424 spanning a conflict, but the queries do not prove that
this one car explains its entire stop. Exact low-level blocking in these two
cases remains UNKNOWN; a permanent dependency circle is not established.

Good controls are N_s7/chance2000_17, day_019 and chance1000_16. The first two
match bad controls' family/day routes with different seeds; the third is a
different learned day. None has a 100 s local stop in its recorded window.
All 51 isolated Sambuu trials passed. The 0.2 m storage screen fails for a
5 m car, but that does not remove internal storage. Four entry-lane variants
require a lane change on a tiny connector; they still finish alone. Average
optimistic workload peaks at 0.2165. **ASSUMED interpretation:** interacting
internal queues and fragile lane paths remain candidates. Missing paths were
not observed in isolation; actual average overload remains unresolved, while the precise two unresolved stops need
further examination. Physical signal timing and junction boundaries are UNKNOWN.

## 3. Zaluu: wrong-lane and yield-queue starts both occur

**MAPPED (OpenStreetMap):** the main one-way roads have three lanes, the Zaluu
roads two, and the central nodes have signal tags. **OUR CHOICE:** the light
programme and priority at 8708814705/06. All three normal connectors between
the named junctions are 0.2 m, each with two lanes. Painted turns, actual
priority and real signal timing are UNKNOWN.

| Bad morning | First long-stop car / location | Stop begins | Lift |
|---|---|---:|---:|
| N_s42/chance2000_18 | v83656 / 226346896#1_0 | 831 | 1131 |
| N_s42/chance1000_20 | v30803 / 159026667#2_1 | 979 | 1279 |
| N_s7/day_016 | v50218 / 159026667#2_1 | 1181 | 1481 |

**VERIFIED (recordings and connections):** v83656 needs `159026667#2`, which
requires lane 1 at 8708814705, but reaches the end of lane 0. Its best-lane
query asks for a lane change. v44509 starts a yield stop nearby three seconds
later; the northbound queue subsequently blocks the small junction. The precise
car that prevents v83656's lateral move is UNKNOWN from the recorded queries.

In the other starts the car is already yielding on `159026667#2_1`, wanting
`134128746#1`. At 999 s v30803 reports northbound v38867 only about 0.10 m ahead
along the connecting route; v38867 is waiting toward the central light. It
remains stopped even during a later green. On day_016, v50218 is similarly
held by the northbound queue: at 1280 s its chain reaches v23675 and v25765
inside the central left-turn path. Their next signal is hundreds of metres
away, so that distant red is not evidence for their immediate stop. The exact
last blocker of these internal queues remains UNKNOWN.

All three good controls use the same family/day routes with another seed:
N_s42/chance1000_18, N_s42/chance2000_20 and N_s7/chance1000_16. All 69 isolated
Zaluu trials passed. Four entry-lane variants need a connector lane change,
including the three right-turn routes from `90810958#0~2` that must reach lane
1 of `226346896#1`. That is a verified fragility, not an impossible route.
The optimistic workload peaks at 0.1582. **ASSUMED interpretation:** short
connector lane choices and queues extending across yield paths can initiate
different failures with the same routes; average demand alone is not proved
too high. Adding lanes or extending green lacks mapped justification.

## Limits and checks on the brief

VERIFIED corrected source totals: N_s42 1,667, N_s7 1,673 and D_s42 291 lift
events. The partial notes and the first parser missed one collision-related
lift: v40964 against v53755, N_s42/chance1000_20 at 1387 s on
`:3398626971_2_0`. It is outside the three areas and after that recording's
1299 s stopping time. The final parser includes it and rejects unknown lift
formats. These three areas account for 1,683 of 3,631 events (46.35%); the
named junction groups alone account for 1,111. The partial Zaluu denominator
mixed untouched and altered-map experiments.
In the supplied untouched corpus there are 10 bad Zaluu mornings: the named
yield lane appears among the first three lifts in 8, the wrong-lane lane in 5,
not 13/16 and 7/16. No altered-map run was used here.

VERIFIED: all six junction request tables and both complete light programmes
match bench60. This does not prove that old and new city runs have identical
traffic or all surrounding geometry. Physical capacity, actual priorities,
painted turns, signal observations and the final blocking cause in the cases
identified above remain UNKNOWN. The isolated tests reject unconditional
route impossibility; they do not identify a repair or validate the city model.
