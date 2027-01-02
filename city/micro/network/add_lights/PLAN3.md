# Round 3 for R43 (Хайлааст): written 2 January 2027, before its data exist. NOT RUN YET.

SOFTWARE TEST. No simulation has passed an exam.

**Round-2 verdict stands:** R43 `rule` = SHOWN FAULT, so R43 is not in any map. This plan does not change it.

**What I found afterwards.** I repeated one round-2 morning (D_s7, day 17) and kept both lanes of every counted
overlap. All 19 without and all 26 with the light are two cars driving in OPPOSITE directions (177 to 180 degrees)
along Чингэлтэйн өргөн чөлөө, whose inner lanes our map draws 0.1 to 1.8 m apart (a lane is 3.2 m wide). PLAN2.md
left such pairs out only when both cars were on ordinary road. Here one of them was crossing the mouth of a side
street, which SUMO stores as "inside a crossing". None was inside the crossing that gets the light. SUMO does not let
cars of these two directions influence each other, so the pair is a fault of the picture, not of the traffic.

**The one change of definition.** A pair pointing more than 150 degrees apart is `stacked` (counted apart, not a
fault) unless BOTH cars are inside the crossing under test, the joined junction that gets the light. Everything else,
all four tests, the limits and the control, stays as in PLAN2.md.

**Data nobody has seen.** The 20 learning sequences of comparison 1 with the corrected map and main-road trips
(D side, random numbers 101 to 120). Their last morning is repeated once each to get arrival times, and only after
that comparison has been judged. These are 20 separately learned mornings, which is better than round 2. If fewer
than 20 finished, all finished ones are used and the number is printed; below 16, no verdict.

**Cases:** `none`, `none2`, `rule`, `alternative`, as before. **One run of this plan; its verdict is final** for
this drawing of the street. If it shows a fault, R43 needs a corrected drawing first, not another definition.

**Limit of this test:** building trips (N) are not in it, because comparison 1 has none.
