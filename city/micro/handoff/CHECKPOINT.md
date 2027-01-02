# Development checkpoint, 2026-12-31 12:20 UTC (20:20 Ulaanbaatar)

**NEWEST (2 January 2027, 17:45 UTC). RING TESTS DONE, AUDIT OF TEMPORARY RULES DONE.** `../network/ring_rules/RESULTS.md`: with only the illegal left closed, locked mornings fall from 69 to 5 of 100 (2-11 %), no one-way street needed.
The 5 start with a left turn into the slip road at the bridge lights: legality UNKNOWN, question to the owner. `../network/temporary_rules/`: one strong suspect in our maps (Khusug Trade loop, a 21-day trial of March 2023) and several announced turn bans that our maps lack.
Full-city copies with only the illegal turn closed: `/home/lane/data/turnfix/` (rebuild with `close_turn/remove_turn.py`, fingerprints in the audit's README). Comparison 2 waits for the owner's answers on register rows 2, 4, 15, 16.

**19:22 UTC: crossings drawn too close together** (`../network/close_pairs/README.md`): 2,100 pairs; none of 12 sampled groups passed the safety checks, so no automatic city-wide repair. No map changed. No developer lane is running now.

**18:40 UTC: turns a car cannot make** (`../network/tight_turns/README.md`): cause of most collisions left on the ring. Two repairs tried, both FAIL. Nothing changed in the map; question to the owner (register row 17).

**BEFORE (2 January 2027, 17:00 UTC). THE ONE-WAY RING IS OUTDATED.** Owner: east and north side of the Zaisan ring are two-way today, the sharp left turn at the bridge is illegal (`../DECISIONS.md`). Every note below about a "corrected" one-way or widened ring is history.
The old maps (bench60, v25p) had these two sides right and are unchanged. Comparison 1 is not affected by the ring (both maps two-way); both contain the illegal turn. New maps and tests: `../network/ring_rules/PLAN.md`. South and west side UNKNOWN: always run all four cases.
Comparison 2 stays on hold until the audit of other temporary rules is done.

**NOW (2 January 2027, 11:15 UTC). COMPARISON 1 IS JUDGED: ACCEPTED.** Delay per car on the corrected map (v25p) is 0.77-0.83 of the reference (90 % range 0.75-0.86, limit 1.25): `../compare/comparison_1/RESULT.md`. Main-road trip ends, 30 % of the cars, SOFTWARE TEST.
**FOUND 12:20 UTC: the ring around Zaisan hill is one-way by day, both our maps have it two-way.** Lane `one_way` (GPT-6.1 Sol, high; runner `S/dev/lanes12`) builds the correction, moves trip ends, and makes a study area around Zaisan with all modelled cars.
The older city model (the one with the exam) has the same fault; correcting it means a new exam. Comparison 2 is ON HOLD for this reason (`../compare/comparison_2/PLAN.md`, nothing run).
**R43 Хайлаастын уулзвар passed round 4** (0 collisions in 20 mornings with the repair; `../network/add_lights/README.md`): it enters the next provisional map as `fixed`.
**Ring, 13:05 UTC:** the lane's patch removes 28 wrong-way road pieces; no place becomes unreachable, all 87,841 trips kept (172 with a moved end). It left one lane on three sides, but OpenStreetMap says two lanes in one direction by day, so the chief engineer wrote `widen_ring.py`
(two lanes; no left turn from the bridge, REPORTED by the traffic centre; 121 lane-to-lane movements driven by one car each, no new SUMO warnings, every conflict has a rule). Real lane markings are UNKNOWN. Lane part 2: `lane_briefs/one_way_part2.md`. Ten learning mornings of the Zaisan cut-out with all modelled cars are running (`S/dev/ringtree`).

**Zaisan with all modelled cars, 13:55 UTC (SOFTWARE TEST; no car-by-car simulation has passed an exam; the exam in `city/results/exam.txt` covers only the static model).**
- NULL RESULT: the large cut-out (to 1.3 km north of the bridge) locks up completely after about 70 minutes: in ten learning mornings 5,681-7,253 of 16,846 cars finish. The two-way map does the same (5,964 on its first morning), so the ring correction is not the cause. The first full roads are crossings 0.7-1.2 km NORTH of the bridge, where all light timings are ASSUMED. Open fault; nothing about the ring can be concluded from that area.
- Smaller question: the same maps and cars, cut 200 m north of the bridge (`S/dev/south`, rules in PLAN.md written before the first run; 3,738 trips, about 5 s per morning). ASSUMED: nothing north of the bridge holds cars up. It therefore cannot show a queue coming back from the city or a real driving time.
- First result, not yet repeated by the lane: corrected ring, every car finished in 45 of 45 mornings with frozen routes (0-8 collisions per morning in the 40 extra seeds, mean 2.9), but 2 of its 10 LEARNING mornings did not clear (2,687 and 3,659 finished). Two-way ring: 0 of 5 cleared (1,724-3,652 finished). Each map used its own learned routes and the counts of mornings differ, so this is not yet a fair comparison. Lane part 3 (`lane_briefs/one_way_part3.md`) runs 20 paired seeds and looks for the cause of the lock-ups.
- **Update 15:38 UTC.** Lane `one_way` finished and reviewed: 20 paired mornings, every car finished in 20 of 20 on the corrected ring, in 6 of 20 on the two-way map. In later mornings the corrected ring locked up in 1-5 %. Cause FOUND (`../network/one_way/LOCKUPS.md`): two places where crossings lie so close that no car fits between them. With both changed 0 of 300 mornings lock up, without 7 of 300; all 22 lock-ups started where predicted. One of the two is a turn whose permission is UNKNOWN: question for the owner, the turn stays until answered.
- The full map has 2,100 such pairs (159 used by more than 100 modelled cars). Lane `close_pairs` looks at them next (`lane_briefs/close_pairs.md`).
NEXT, in this order: `close_pairs`; one new map with all corrections; comparison 2 with it; then the plan for the fourth jam place.
Also: a JICA report with a traffic survey of 2022 was found. Its count tables are NOT read and stay sealed until the owner and adviser decide.

**Earlier (1 January 2027, 17:00 UTC).** Owner decisions: `../DECISIONS.md`. Method for comparing maps, frozen before any run: `../compare/METHOD_1.md`.
- **COMPARISON 1 starts from this checkpoint** (bench60 against v25p, 20 learning sequences on each map, 480 mornings of driving in the computer). Fixed copy of the project: `/home/cmp/repo`, results: `/home/cmp/comparison_1`, start and restart: `bash /home/cmp/start.sh`
  (continues after the last finished morning). Look only at health: `python3 city/micro/learn/sequences/status.py /home/cmp/comparison_1` inside the copy; it hides all traffic numbers. Judge ONCE at the end: `python3 city/micro/compare/method1.py /home/cmp/comparison_1`.
  Nothing in the copy, the maps or the trip tables may be changed until then. The number of simulations at once (`--jobs`) may change; it does not change the result.
  Known before the start: the tool often cannot tell for a map that is really 40 % worse (it said FAILED in 52 and 80 of 300 made-up trials, otherwise CANNOT TELL); it never accepted one that is 25 % worse (0 of 300, twice).
- **2 January 2027, 06:00 UTC.** Fourth jam place (Төв шуудан, Peace / Chinggis / Sukhbaatar) studied and reviewed: `../network/jam4/RESULTS.md`. NEXT there, after comparison 1 is judged: write a plan, then test the published 2022 light (4 phases, 140 s)
  and the missing left-turn ban from the west, each alone, on learned routes. Answered by a local person: the loop through both slip roads is impossible and illegal. Tool and one-car tests: `../network/close_turn/`; the changed map is only a test copy so far.
  Known side effect: the older city model (the one with the exam) also sends cars through this loop; correcting that model means a new exam.
- **2 January 2027, 05:10 UTC.** Developer lanes: GPT-6.1 Sol, high, on the Codex subscription (upgraded by the owner; tested 05:01 UTC, weekly use 0 %, resets 9 January); what people see (app, viewer, maps) goes to Sonnet 5.6, medium; planning, review and the hardest work stay with the main session. A pause for Sonnet lanes lasted ten minutes;
  one Sonnet task started in it runs to its end: how the fourth jam place begins (`../network/jam4/`). An empty file `S/dev/CODEX_PAUSED` stops `resume.sh` and `again.py` from starting Codex lanes (not present now).
  The computer restarted at 04:50; comparison 1 continued from 267 of 480 mornings.
- **2 January 2027, 01:40 UTC.** Lane `add_lights`: DONE, in the project (`../network/add_lights/`). Its first rule rejects an unchanged map too (44-100 %), so round 1 = CANNOT TELL. Round 2 (rule fixed first, 16 unused mornings, control passed):
  R16 with "left turns give way" shows no extra fault and may enter a PROVISIONAL map; R43 (Хайлааст) SHOWN FAULT, out. The extra overlaps there are cars of opposite directions drawn on top of each other (known drawing fault), so
  `add_lights/PLAN3.md` fixes one corrected test, to run ONCE on the 20 last mornings (D side) of comparison 1 AFTER it is judged. Then build map v25y (v25x + the lights that passed) and compare it with the reference. R28, R40: place unknown, out.
  Ready: `python3 round3.py /home/cmp/comparison_1` (needs the folders `work/` from `S/dev/addlights/tree/micro/network/add_lights`, so copy the newest .py and .md files there and run it there with `DATA_ROOT=/home/lane/data`). It refuses to run before `result.json` exists.
  Open, small: 9.4 km of lanes (0.08 %) are drawn on top of the opposite direction; only a picture fault, seen in the app. A repair would move shapes only.
- **2 January 2027, 03:45 UTC.** v25y with the R16 light only is BUILT: `S/dev/streets/v25y_r16/working.net.xml.gz` (recipe and hash in `../network/add_lights/README.md`), breakage check passed, not compared yet. If R43 passes round 3, build it again with both.
  New fourth place that jams now and then: Peace Avenue / Чингисийн өргөн чөлөө (`../network/jams3/RESULTS.md`, point 5); not studied yet.
- Lesson: before a rule that looks for "anything new" is trusted, apply it to two runs of the same map.
- Lane `entry_check`: DONE, in the project (`../audit/entry_check/`). 432 short runs: of 73 published sentences 62 stand, 9 weaker (note added in each document), 2 withdrawn (already known). Ten of the twelve full-traffic junction cut-outs left thousands of cars outside. Every new cut-out study must use `entry_guard.py`.
- Lesson on token use: a lane that looks again and again at slow runs re-reads its whole text each time (99 % of 60 million tokens). Long runs go to an ordinary program; the lane is woken when they are done. Old raw outputs in `S/diag2/runs`, `S/dev/pilot`, `S/dev/learn/v24c` are compressed (gunzip gets them back).
- Lane `building_gap`: DONE, in the project (`../demand/building_gap/`). Longer routes, twice the turns, uneven load on crossings; not piling up at starts. All 18 mixtures: moving destinations to the main road removes 90 / 75 % of the extra lifts, starts 60 / 49 %, both 55 / 63 %; half of the extra delay stays. `RECALIBRATION.md` = proposal, nothing fitted, WAITS for a decision of owner and adviser.
- Lane `left_turn`: DONE, in the project (`../variants/sambuu_left/`): CANNOT TELL; the order of the four rules changes from morning to morning (3 mornings). Real rule still UNKNOWN.
- Lane `reported_lights`: DONE as far as useful, in the project (`../network/reported_lights/`). Missing in our map: 11-р сургууль, ХААИС, Гэмтлийн эмнэлэг, Хайлааст. City runs stopped at 9 of 80: repeat on the map with corrected lanes.
  The app's question list has 14 places now (three missing lights added). The owner's private page does not show this list.
- Lane `stand300`: DONE, in the project (`../learn/stands/`). 0-8 cars per morning stand 5 minutes (15 runs, 5 learned days x 3 seeds, v25p, main-road trips); diagnostic only. Comparison 1 uses an earlier copy of the counter with the same counting rule.
- Lane `lane_counts`: DONE and CLOSED after six rounds, in the project (`../network/lane_counts/`). Only Чингэлтэйн өргөн чөлөө and 90 m of Ногоон нуурын гудамж are strong cases, no fault in the whole city. Both corrected drawings rejected (1 and 2 collisions in 10 runs, old map none). No v25l; KNOWN FAULT stays in v25p and v25x. Measuring fault found in this cut-out: 348 cars waited about 19 minutes to ENTER it, so its delay figures are withdrawn (city runs: waiting to enter is 0.1-1.4 s per car, not affected).
- Older, 15:45 UTC:
- Lane `city_view`: reviewed, two rounds, in the project (`city/view/CITY_PLAN.md`, `UNKNOWN_REVIEW.md`; player in `city/micro/viewer/city_*`). Whole morning, 26,352 cars, follow a car, longest queues, reason for standing (33 % of stops: cause not recorded).
  The full recording (54 MB) is not in git; rebuild: `record_city.py`, `pack_city.py`. The owner has a private page with it.
- Lane `method` (tool, resumable runner): judge is sound; second round for three simulations at once, waiting instead of failing when memory or disk is short, standing cars (`handoff/lane_briefs/method_round2.md`). Then comparison 1.
- Lane `stand300`: counter proven not to change the traffic; 15-run spread study running. Lane `reported_lights`: 51 reported lights checked against our map; test of a light at Хайлааст with three ASSUMED programmes running. Lanes `left_turn`, `building_gap`: running.
- **New, 16:05 UTC.** Adviser's evidence checked: the light at Хайлаастын уулзвар is HIGHLY PROBABLE, timings UNVERIFIED; the left turn at Гэсэр stays UNKNOWN in all three points (`../DECISIONS.md`).
  Found on the way: the city writes that the avenue from 32-ын тойрог to Хайлаастын уулзвар has four lanes in all; BOTH our maps have four in each direction. Lane `lane_counts` (brief in `lane_briefs/`) looks for the same fault in the whole city and
  builds a candidate for this one road. Nothing is changed in any map yet. Tests of a light at Хайлааст made on the present map must be repeated if the lanes are corrected. Comparison 1 is not touched: both maps have the same lanes there.
- After a restart of the computer: `bash S/dev/resume.sh`, `bash S/dev/wait2.sh`. Runners: `S/dev/lanes8`, `S/dev/lanes9`, `S/dev/lanes10`. Older notes follow.

**RUNNING since 1 January 2027, 10:44 UTC.** Developer lanes on the owner's Codex subscription (signed in by the owner; model and effort checked in the tool's own record; no API key):
`jams3` (how three jams begin), `compare_maps` (comparison tool for noisy runs), then `show_jams` (recordings for the app). Two at a time. Runner `S/dev/lanes6/runner.py`
(`runner.log`, `state.json`, `results/`), briefs in `handoff/lane_briefs/`. It starts nothing new above 60 % of the weekly allowance or below 2.5 GB free disk.
Lanes work in `/home/lane/work/<lane>` on a filtered copy; since today the project folder and the scratch folder are locked for their account (before, the sealed tables could be read;
the recorded commands of all earlier lanes show that none did, except one test of the lock by the main session).
`compare_maps` is reviewed, corrected once and in the project: `city/micro/compare/`. Five mornings can never decide under its rule; lifts are too noisy a measure on their own.
Owner and adviser must set the limits; nothing is set.
Done since: D_s7 and its chance test (`learn/results_v25p/README.md`): on the new map building trips lift 4-6 times as many cars as main-road trips, both seeds; new against old map with main-road
trips CANNOT TELL. `jams3` is in `network/jams3/`. The app `city/view` shows the three jams (recordings 7-11). Running: lane `short_links`, crossing test seed 7. At most 5 city simulations at once (2 GB each): six filled the memory.
Done by 13:40 UTC: `short_links` (no repair: too short for a car, one joined junction cannot keep the lights), crossing test seed 7 (no candidate; `closed` met all limits for seed 7 only), and the light at
Самбуугийн (`network/jams3/RESULTS.md`, point 4): left turners wait inside the junction; real light and real turning rule UNKNOWN, needs someone who looks. No lane is running.
Question 3 to owner and adviser now has numbers (`compare/README.md`): judge maps by delay per car, 20 different mornings; lifted and unfinished cars stay in the report and can only veto. Not decided.
The computer shut down during the pause. `S/dev/resume.sh` (log `resume.log`) continues the learning run D_s7 + its chance test and the crossing test for seed 7. After another stop: start
`resume.sh` and the runner once each; both continue. Judge the two tests only by the rules already written (`split_crossings/PLAN.md`, `learn/results_v25p/DECLARED.md`).

For a **fresh architect session** with no memory of the earlier work. Read `/CLAUDE.md` first (roles and rules), then
`city/micro/ARCHITECTURE.md`, then this file. The owner is learning to code: explain everything in plain words.

Label of every micro result: SOFTWARE TEST, not traffic. Exam of the older static model (`city/results/exam.txt`): routes
11 % median error (10/10), junctions 11 % (5/6 within 35 %). **No vehicle simulation has ever taken an exam.**
87,841 trips/h is a calibrated scenario (20 kept settings: 71,049-112,736), never "measured".

**2 January, 06:30 UTC.** Study of outside traffic measurements finished as a desk study: `city/micro/validation/`. Waiting for the board: 8 decisions at the end of `FEASIBILITY.md`.
Until decided, the driving times in `city/private/` are not to be used for anything new. Comparison 1 was not touched and is still running.

## 1. Where the code is
- Repository `mazalaceo/city-traffic`, branch `ccr-fc32bb1c-r7iib7` (it is also the default branch, so no pull request).
- Last development commit before this file: `9a9b703`. Uncommitted work at that moment: **none**.
- S = `/tmp/claude-0/s/745594638849/scratchpad` is the container's work folder (42 GB). It is NOT saved by GitHub and
  disappears with the container. What matters of it is in the bundle (section 4).

## 2. Running when this was written (leave them alone)
Route learning, frozen map (F) against new map v24 (N), 26,352 trips, 20 mornings each, in `S/dev/learn/v24`:

| run | process then | state then |
|---|---|---|
| F_s42 | 498 | morning 16 of 20: 52 teleports |
| N_s42 | 499 | morning 4: teleports 1764, 1075, 385, 258 |
| N_s7 | 845 | morning 2: 1721, 1257 |
| F_s7 | 846 waits, then starts after F_s42 | - |

The learning agent watches them and writes the result. A stopped run continues from its last finished morning:
start the same command again. The gate and expectations were written first (`DECLARED.md` here): mean teleports of mornings
16-20, N <= 1.25 x F for seed 42 AND 7. If N fails, one diagnosis run D_s42. Do not change either.

## 3. Commands
```
pip install eclipse-sumo==1.29.0 traci==1.29.0 sumolib==1.29.0 numpy numba pytest       # Python 3.13
export S=/tmp/claude-0/s/745594638849/scratchpad      # scripts contain this path: unpack the bundle there
cd $S/dev/learn/v24 && python3 prepare.py && python3 drive.py N_s42 20      # learning run (arms F_ N_ D_, seeds 42 7)
sh city/micro/handoff/build24.sh --evidence $S/diag2/evidence             # rebuild map v24 (needs pyarrow and shapely)
cd city/micro/pilot/enebish && python3 run.py --help                       # corridor (README there: every version)
cd city/micro/viewer && python3 make_page.py --help                        # recording -> web page with moving cars
cd $S/diag2/bench && sha256sum -c SHA256SUMS                               # the frozen benchmark is unchanged
```
Tests (each folder: `python3 -m pytest -q`), run for this checkpoint: checks 96, streets 26, working_v2 24 (1 skipped),
observe 24, viewer 18, learn 17, ikh_mongol 12, junction_load 12, central_post 11, junction_repair 9, enebish 28.
**277 passed, 1 skipped, 0 failed.** With `WORKING_V2_BUILD=v24` one test fails as it should (forced lane changes).

## 4. The bundle (large files, given to the owner, not in this public repository)
Unpack in S: `tar -xJf ub_checkpoint_partN.tar.xz`.
1 = frozen benchmark, road download, light evidence, all scratch scripts and small results. 2 = map v24.
3 = buildings and Overture map files (only to rebuild v24 from nothing).
```
5866e2b32db1943956c8249fe044d9d8b39128893c0543b373964a7f56d89294  ub_checkpoint_part1.tar.xz
927bfcf091afb90ba927c26f4ebbbf3ee16bf43c71c11f61636321f0c1588ffa  ub_checkpoint_part2.tar.xz
0e36271f9807b47a554dcdb70d5f0b528ba2056c2e19246a366566d7235a6202  ub_checkpoint_part3.tar.xz
v24 inside part 2:
4adc61cce3797689890a457a8f67bf37bf16e94267620263b76e921d03fe0031  working.net.xml.gz
65b9b1e365277dfc51db5e178e664b52e64d5381c6b123b2018ea08e469645fb  raw.net.xml.gz
7e47ba77ce204104a6147449437612d761cad64d0c2d46c03ff2d884cd762dd4  trips.xml
60e93d48218399da75488eb29af23ef818697fafda9f89f5eee600606f09cf27  working.osm.xml
```
Left out on purpose: keys, licensed driving times, all count tables, report PDFs and pictures, council transcripts.

## 5. State of each part
| part | state |
|---|---|
| `checks/` | works: lights, accounting, overlaps, gridlock, stuck, choke, blocked turns. Limits provisional |
| `viewer/`, `observe/measure` | work: moving cars; measuring from video (no video yet) |
| pilots central_post, ikh_mongol | run; lights partly assumed; not verified |
| corridor `pilot/enebish` 4.2 | **unreliable**: at 50 % of the cars locks with seed 44, not with 42, 43. 4.3 rejected |
| `network/junction_repair` | places 1, 2, 6, 8, 10, 11 accepted; 3, 4, 5, 7, 9 open; 12 candidate |
| `network/working_v2` v24 | **not accepted**: roads alone 294/379 teleports, limits 266/421 (seeds 42/7); with building-door trips 1,778/1,586 |
| `network/junction_load` | 8 of 345 places over capacity even on the generous reading |
| `learn/` | works; comparison running; stop rule not approved, never write "converged" |

## 6. Decisions in force
- Board and owner approved: pilot first; static model for screening, SUMO for vehicles; one road map; repeated-day learning.
- Never cut demand, raise capacity, or choose an assumption because traffic flows better. Pass rules are written before runs.
- A corridor version passes only with three seeds. Lane paths and small-street joins are off. Trip ends stay at buildings.
- Owner cannot answer junction questions or visit: they are **UNKNOWN**, including Баянхошуу x Толгойт and Алтай-3.
  Test plausible alternatives with the same trips and report what the conclusions depend on.
- The corridor may be shown while it jams, labelled as an unvalidated diagnostic simulation.
- The advisor runs the board; the main session never starts `./council`.
- Sealed: `city/data/junction_counts.csv`, `data/traffic_counts.csv`, `city/private/`; six historical junctions are restricted.
- The owner allowed GPT-6.3 Astra (high effort) implementation lanes through the OpenAI key until **2027-01-01 10:04 UTC**
  (18:04 Ulaanbaatar). Exactly that model or none; no other billing. The key is a protected network secret for
  `api.openai.com`: programs send requests without it and the proxy adds it. Lane work is a draft until the architect reviews it.

## 7. Unresolved
1. Place 1 (47.90171, 106.89314): 443 cars/h want the southbound left turn from Нарны гүүр into Дунд голын гудамж; about 38 pass.
   Legality settled as far as public sources go: **allowed, medium confidence**. The ban due 2025-01-06 was postponed that day with no
   new date and none was found later (`city/micro/evidence/`). Whether it has an arrow is UNKNOWN. Still run it as arrow, give-way and
   banned, because a missing announcement is no proof.
2. Corridor: light and turns at Энэбиш x Хувьсгалын зам; merge at 47.92785, 106.90488; left arrow at Энэбиш x Эх нялхас.
3. Two overloaded junctions without a mapped light: 47.92166, 106.81668 and 47.92156, 106.84668.
4. v24: is the jam a product of empty-road routes? (running). 298 forced lane changes. Repaired v24 not yet simulated.
5. 12.2 km of street where the two directions are drawn too close. 6. The junction count table is still in the public repository.

## 8. Main assumptions
Light plans except where a report gives them; all-red 0 s (JICA found none, historical, provisional); lanes at short pieces;
driver settings; teleport after 300 s in city tests, off in pilots; learning settings (table in `learn/README.md`).

## 9. Next steps
1. Take in the learning result. 2. Place 1 legality, then variants (protected, permissive, prohibited with rerouting), same trips.
3. The same for the corridor junctions and the two junctions of 7.3. 4. Junction repairs on v24, then its gates and load test.
5. Corridor recording for the owner. 6. Trip ends: justify from data, never from flow. 7. Link the vehicle view to the older app.

## 10. Implementation lanes (added 12:30 UTC)
Exact model and effort confirmed from the service's own answer (gpt-6.3-astra, high). Everything is in `S/dev/lanes/`:
`runner.py` (copy here: `lane_runner.py`), `runner.log`, `state.json` (status, tokens, thread of each lane), `results/<lane>/`
(`work.patch`, `REPORT.md`, `files.txt`). Lanes work as the limited user `lane` in `/home/lane/work/<lane>`, on a copy without
count tables or exam data, on one processor, and cannot push. Three at a time: variants, app, tests; then ends, audit, lanes, speed.
Briefs: `lane_briefs/`. Each lane builds, then reviews itself once. A lane stops at 60 million tokens (about 98 % of them cached).
Hard stop 2027-01-01 10:04:27 UTC in the runner, and a second independent stop one minute later (`watchdog.sh`).
**To review a lane:** read its REPORT.md and work.patch, rerun its tests, check its key numbers, then `git apply` only its own folder.
If the runner died: `cd S/dev/lanes && setsid nohup python3 runner.py >> runner.log 2>&1 &`; it continues lanes and refuses to run twice.
The public-evidence search is done: `city/micro/evidence/` (40 facts with links; suggestions not yet in the model).

### Update 15:45 UTC
**All finished lanes are reviewed and committed** (app, tests, ends, audit, lanes, speed, variants, fix_checks, fix_gates, fix_learn).
Tokens so far: about 225 million, about 99 % of the input cached. The exact numbers are in `S/dev/lanes*/state.json`.

| Running now | Where | Then |
|---|---|---|
| lane corridor44 | `S/dev/lanes3/` | review, run its tests with real SUMO connections, commit |
| lanes junctions, compare_view | `S/dev/lanes4/`, base copy `/home/lane/base4` (this project at 52db160 without the 85 left-out files) | the same |
| load tests on v25p against bench60, seeds 42 and 7, then v25b | `S/dev/load60/progress.log` | gate: cars lifted <= 1.25 x control on both seeds; put the table into working_v2/README |
| learning, F_s42, N_s42, F_s7, N_s7, 20 mornings each, about 90 minutes a run | `S/dev/learn/v24c/` (rules in DECLARED.md, code frozen at 92d110c) | `python3 report.py F_s42 F_s7 N_s42 N_s7`, once |
| trip-ends study on v25p | `S/dev/ends60/study.log`, tables in `S/dev/ends60/out/tables` | compare with `city/micro/demand/results`, replace, remove the warning |

- First number (one seed, no verdict): v25p with trips from building doors lifts 1,474 different cars (1,774 lifts; 1,778 with the wrong speeds).
  So the wrong speeds were not the cause of that jam.
- Every lane shares the cutoff 2027-01-01 10:04:27 UTC and the watchdog. If a runner died, start it again in its own folder; it continues.
- Lane results are complete only after "step 2 completed". Try a lane's code on real recordings too, not only on its own tests.
- The disk is nearly full (about 6 GB left). Raw recordings of finished, repeated studies can go; tables and code are in git.
- Not started: lane-continuity ranking on v25p; accepted junction repairs on the working map (after lane junctions); whole city with them.
- Junction questions the owner cannot answer are recorded as UNKNOWN in `evidence/junction_facts.csv`. No field visit is expected.

### Update 17:20 UTC (replaces the table above)

**Finished and published:** compare view in the app; load tests; trip-ends study; detours study (`network/detours/FINDINGS.md`).
All SOFTWARE TESTS; no car-by-car map has passed an exam.
- Load gate, cars lifted, seeds 42 / 7: control 48 / 71 (limit 60 / 88); v25p with main-road trips 203 / 203 (corrected, was 160 / 152); v25p with building trips 1,474 / 1,754;
  v25b 1,390 / 1,920. **All new maps FAIL.** Table and two diagnostics in `network/working_v2/README.md`.
- Building trips jam more because of WHERE they drive on main roads. Not joining from small streets (97 % of the gap stays without it), and
  only partly more driving (21 %). One seed.
- Learning on the old map (F_s42), mean lifts of mornings 16-20: 69 (278, 12, 10, 35, 11). Declared limit for N_s42: 86.

| Running now | Where | Then |
|---|---|---|
| lane corridor44, step 1 (step limit 18:34 UTC, then it resumes) | `S/dev/lanes3/` | review, real SUMO connections, commit |
| lane junctions | `S/dev/lanes4/` | the same, then put accepted repairs on v25p and repeat the city test |
| lane mapgap: why v25p jams more with the SAME trips | `S/dev/lanes5/`, brief `lane_briefs/mapgap.md` | review; the causes decide the next map repair |
| learning N_s42, then F_s7, N_s7 | `S/dev/learn/v24c/progress.log` | `python3 report.py F_s42 F_s7 N_s42 N_s7`, once; judge by DECLARED.md |

**17:20-18:00 UTC: all lanes stopped. The OpenAI account answers "Quota exceeded. Check your plan and billing details."** The runners are
switched off; no other model or payment route is used. State, threads and work folders are kept, so the lanes can continue where they were:
start `python3 runner.py` again in `S/dev/lanes3`, `lanes4`, `lanes5` (before the cutoff), after the account has credit.
Finished before the stop: corridor44, all 36 simulations (main session finishes checks and text); mapgap, the old map's routes driven on v25p for
seed 42 (125 lifts), seed 7 repeated by the main session; junctions, base runs of 8 places. Usage of all lanes: 307.8 M tokens, 303.2 M of them cached.

**19:05 UTC: two of the three stopped lanes are finished by the main session.** Do not restart corridor44 and mapgap (marked done in their
state files); only `junctions` (`S/dev/lanes4`) is open.
- Corridor 4.2s (`pilot/enebish/README.md`): 42 runs with split2. All trips finish at 25 %; at 50 % runs lock by chance, in or behind junction 2.
  Only "who goes first at the south merge" is SENSITIVE without locks (25 %: about 2.5 or 3.7 minutes per trip).
- Map gap (`network/mapgap/FINDINGS.md`): the gap stays unexplained by a single drawing fault. SUMO lifts only the first car of a lane, so lifted cars
  are a poor yardstick between maps. The old FAIL stays. **Open for owner and adviser:** a cut-independent measure for the next map comparison.

**20:40 UTC: learning, seed 42 complete.** Mean lifted cars, mornings 16-20: old map 69.2 (278, 12, 10, 35, 11), new map with building ends 53.4
(47, 16, 14, 60, 130). Limit 86.5, so this half passes. The gate needs seed 7 too (F_s7 running, then N_s7, about 02:00 UTC): NO verdict yet. The old map's
mean hangs on one bad morning; without lifted cars as the yardstick the new map is slower (trip 14.2 against 10.0 minutes, partly longer trips) and
57-107 cars per morning do not finish (old map mostly 7-9). SOFTWARE TEST.
**Junctions:** the main session took the lane over. The lane's plan, drawings and judging code are used as they are; remaining trials run from
`/home/lane/work/junctions` (list `S/dev/junction_jobs.txt`, log `S/dev/junction_runs.log`). Seeds 49 and 50 only for repairs that pass seeds 42-44.

**1 January 2027, 01:00 UTC: learning gate FAILED** (rule fixed before the runs: mean lifted cars of mornings 16-20, new map at most 1.25 times the old map, both seeds).
Seed 42: 53.4 against a limit of 86.5, within. **Seed 7: 79.0 (90, 131, 65, 27, 82) against 53.5, over.** SOFTWARE TEST. The one follow-up run the rule asks for
(D_s42: new map, old trip ends) finished: mean 14.6 lifts, mornings 16-20 (one seed, NOT yet a finding). Check running, rule in `learn/results_v25p/DECLARED.md`: chance test and D_s7
(`S/dev/queue3.sh`, log `S/dev/queue3.log`).
**Chance is large:** learned morning on the same map, same cars and routes, other SUMO seed: 24-393 lifts. Five mornings cannot carry a limit of 1.25 times. The verdict stays; the next
comparison needs more runs. The same test for the other three runs is running.
**Mistake found and corrected:** in both tests "new map, old trips" 350 of 26,352 trips (1.3 %) drove only their last road, because their start ramp has no name on the new map.
Cars lifted, seeds 42 / 7, limit 60 / 88: routes planned on the new map 203 / 203 (was 160 / 152); frozen routes 170 / 181 (was 116 / 166). Still FAIL, a little worse. The conclusions
of `network/mapgap/FINDINGS.md` stay. Old map and building trips not affected.
**Split crossings** (`network/split_crossings/`): cause of the locks at places 2 and 6 at a quarter of the traffic; 22 in the city; 42 % of the lifts left after learning (seed 42).
First whole-city attempt not valid. Second, seed 42: lifts at the 16 crossings 190 -> 0 (joined) / 1 (closed), elsewhere and unfinished cars CANNOT TELL: no candidate.
Seed 7 runs (`S/dev/queue4.sh`). Most remaining lifts: jams on two stretches of Их тойруу (at Самбуугийн, at Залуучуудын), in about 6-7 of 15 mornings (`S/dev/where.py`).

**Decision coming for the owner and advisor (after N_s42):** the number of trips and the zone table were calibrated with trips that start on main roads.
With trips from buildings, busy junctions get up to 50 % more cars, so the calibration no longer holds. Choices: keep main-road ends for now, or
calibrate again with building ends on training data only. Lowering the demand by hand is not a choice.

## 11. Wrong speeds in both car-by-car maps (found 2026-12-31 13:30 UTC)
**What was wrong.** SUMO's map converter gives a road without a speed tag 100 km/h (tertiary 80). The city model corrected this long ago
(60, `speed_limit()` in `city/scripts/build_inputs.py`, "804 wrong default speed limits"). The correction never reached the frozen
simulation map or the new map (v24). Pieces concerned: 804 (453 km) and 4,219 (472 km). No gate looked for it.
**Effect** (new map, one draw of 87,841 trips, empty-road routes): 45,363 trips change route.

| Part | Affected? (corrected 13:45: the first version of this table wrongly listed the junction study) |
|---|---|
| City model and its exams (routes 11 %, junctions 11 %) | No: its road list already has 60 |
| Frozen trips and their planned routes (`trips_100.rou.xml`) | No: the city model planned them with 60 |
| Junction load study | No: it uses those routes and the shape of the junctions, not speeds |
| Whole-city runs with the frozen planned routes | Partly: right routes, but untagged roads were driven too fast |
| Runs with quickest empty-road routes: control, new-map load test and its verdict, route learning, trip-end study | Yes: redo |
| Corridor pilot (Баянбүрд - Энэбиш - Эх нялхас) | Its trips are not affected; 6 of its 91 drawn pieces drive at 100. Correct them |
| Central Post and Их Монгол pilots, viewer, checks, app | No: checked, every road in both pilots has 60 or 40 |

**Next.** v25 (speeds corrected), v25b (v25 plus three lanes each way on the Толгойт - Ард Аюуш road), bench60 (the frozen map with corrected speeds,
the new control), a gate against converter speeds, then everything marked "redo". The wrong-speed learning runs were stopped; no verdict from them.
Quick patch used for the first look: `S/dev/speedfix/` (`fix.py`, `compare.py`).

**Decisions (13:50).** bench60 keeps the frozen structure and changes speeds only, so the control differs in one thing. v25 is rebuilt from the source,
because the converter had also guessed ramps on roads it took for 100 km/h. v25p = v24 with only the speeds changed, to tell the two effects apart.
The branch of the new road towards ГССҮТ keeps the default lane count: the reports do not give it.
The wrong-speed learning runs are stopped (`S/dev/learn/v24/STOPPED.md`); they start again from morning 1 with the same gate.

**Changed (14:10).** The rebuild from source lost a real slip road (way 898538239): without the ramp guess it no longer connects. So the map to
work with is **v25p** (v24 with only the speeds corrected). v25b is v25p plus the three lanes, made on the finished map. The rebuild
from source stays an unfinished experiment, NOT USABLE; the guessed ramps are listed in two groups, needed by the map and invented.
