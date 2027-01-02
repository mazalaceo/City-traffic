# Decisions of the owner, the adviser and the advisory board
Newest first. Earlier verdicts stay as they are: a new rule never turns an old FAIL into a pass.

## 2 January 2027, 17:00 UTC (road rules at Zaisan, owner's local knowledge)
1. The sharp left turn at the south end of Zaisan bridge is **illegal**: out of the simulation.
2. Zaisan ring: the **east and north sides are two-way**, one lane each way. The one-way rule of 2023 was temporary. The **south side is unconfirmed** and is looked into separately. (The west side was not mentioned: treated as unconfirmed too.)
3. Keep the old benchmark, rerun the affected tests. **Better results with the one-way ring are no reason to keep an outdated rule.**
4. Look for other temporary traffic rules in the city that became permanent in our map by mistake.
The labels A, B, C of the ring sides (south, east, north) were only an aid for the question. Work: `network/ring_rules/`.

## 2 January 2027, 05:50 UTC (the loop at Төв шуудан)
A person who knows the crossing was shown a drawing of the path "slip road, straight across Чингисийн өргөн чөлөө, other slip road, back on Peace Avenue". Answer: impossible and illegal. So the path is a fault of our map and is taken out
(`network/close_turn/`). This is evidence from the street, given before any effect on traffic was known.

## 2 January 2027, 05:20 UTC (who does what; adds to 05:10)
Sonnet 5.6: everything people see (app, simulation viewer, maps, charts). GPT-6.1 Sol, high, on the Codex subscription: backend. Main session: planning, review and the hardest tasks.
Sonnet's effort was not named again; medium is kept, the owner's last stated choice.

## 2 January 2027, 05:10 UTC (who writes the code)
The owner upgraded the OpenAI plan and took back the decision of 05:00 below. Developer lanes are GPT-6.1 Sol at high effort on the Codex subscription, used when needed. The main session does the hardest work itself.
Still valid: no API billing and no other model without approval.

## 2 January 2027, 05:00 UTC (who writes the code; taken back at 05:10)
For a while the developer lanes are Sonnet 5.6 at medium effort instead of GPT-6.1 Sol, because the owner's weekly Codex allowance would run out before it resets.
No Codex lane starts until the owner says so. Planning, review and the key checks stay with the main session. This replaces the "Work lanes" line of 1 January below.

## 1 January 2027, 16:00 UTC (the adviser looked into two crossings)
1. **Хайлаастын уулзвар:** that a light exists there is HIGHLY PROBABLE. Its timings, phases and whether it works today are UNVERIFIED. Light programs may be tried in experiments under the rules below (several programs, none chosen by its result).
   Checked by us: the city writes 1 km from 32-ын тойрог; our maps give 988-1015 m. A second city text gives 4 km from the avenue to the Хайлааст terminus; our map gives 4.06 km.
2. **Гэсэр сүмийн уулзвар, left turn from the south:** allowed = UNKNOWN, own green arrow = UNKNOWN, own lane = UNKNOWN. The owner cannot confirm them. All cases stay in the test; the one with the best flow is not the right one for that reason.
   Old observations (2023, 2025) keep their date and never stand for today.
3. Neither question stops other work.
Found on the way, not decided yet: the same city text says the kilometre has FOUR lanes in all. Both our maps have four in EACH direction (evidence/junction_facts.csv).

## 1 January 2027 (after the report of 13:50 UTC)
1. **Comparing maps.** Main measure: average delay per scheduled car. 20 independent, matched simulated mornings. Provisional limit 1.25 (new map / reference map). Accepted only if the
   whole 90 % range is inside the limit; clearly over it = failed; range across it = inconclusive. The existing statistical safeguards stay. Delay includes waiting to enter, unfinished trips,
   lifted cars and cars that never entered. Mornings that follow each other in one learning run are NOT independent.
   Lifted and unfinished cars: secondary, can only reject (limit 1.25, only where the statistics can tell); always shown as numbers and shares.
   This is an engineering check against getting worse. Passing says nothing about real traffic, and 25 % worse is not wanted.
2. **Repairs tested only with reduced traffic** may enter an EXPERIMENTAL map, marked provisional. Full traffic test before the reference model takes them. The old benchmark stays; each repair
   can be taken back alone. No false roads, turning rules or lights because results look better.
3. **Cars standing 5 minutes:** count each car once, also if it recovers without being lifted. Diagnostic only, until its spread is known.
4. **Trip ends:** main-road ends are the development reference for now, because the demand was calibrated that way. Building ends continue as a separate experimental track and stay the goal.
   Find out why they lift 4-6 times as many cars, and how to recalibrate with TRAINING observations only. Never lower the demand by hand.
5. **Их тойруу / Самбуугийн гудамж** (the Gesar Temple crossing, Гэсэр сүмийн уулзвар; the turn goes from Их тойруу left into Хувьсгалын зам): whether the left turn is allowed and has its own arrow is UNKNOWN. Test three cases with the same demand: protected, permissive, prohibited (with new routes).
   Show which conclusions depend on it. Do not choose the one with the least congestion. Make a map that a local person recognises.
6. **Continue alone with:** comparison method; the three bottlenecks; corrections supported by evidence; corrected against reference network; route learning; building demand; the app.
   Goal of the app: explore the whole city, choose a car, follow its trip, look at jams, and understand why a car stands.
7. **Checkpoints** saved and pushed before each large experiment and regularly. Next report: progress per part, open problems, computing speed, use of the subscription, newest demonstration, next milestones.
Work lanes: the owner's subscription, GPT-6.1 Sol, high. No API billing and no other model without approval. Validation data stay sealed.

## Kept closed on purpose (1 January 2027)
The public report of the traffic control centre for 2022 mentions car counts at 50 crossings. They were NOT opened or read; only the names of the crossings were seen. Counts we have never used could later serve as a fresh exam.
Owner and adviser decide if and how. Until then nobody, lanes included, opens those pages.

## Separate study of outside traffic measurements (owner, 2 January 2027)
OpenStreetMap stays our editable road map. Study existing driving times, Google Routes API and Roads Management Insights, and design a future validation with own journeys and junction counts as primary evidence.
Limits: calibration and exam data stay separate; the sealed exam stays closed; buy nothing; collect no more Google data; do not scrape Google Maps; do not change the present benchmark; do not delay development.
Result: `validation/FEASIBILITY.md` and `validation/ARCHITECTURE.md`, waiting for the board. Nothing in them is approved yet.
