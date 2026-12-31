# Lane "junctions": junction drawings on the corrected working map v25p
Folder you own: city/micro/network/junction_repair/. Nothing else.
Read its README.md first (12 places, how a repair was judged, what was accepted and why others were not), then network/working_v2/README.md (v25p) and
city/micro/evidence/junction_facts.csv. Data: DATA/v25p (the map to work with, trips, routes, old_to_new.json), DATA/bench60 (the frozen map with correct speeds).
WHY. All repairs were judged on the frozen map with wrong speeds. The city now works on v25p. Cars must not drive through each other, lock or lose a turn.
1. Are the 12 places still there on v25p? For each: same nodes, joined, or changed. Measure the faults as built (overlaps, stuck, service) with city/micro/checks.
2. Carry the six accepted repairs (places 1, 2, 6, 8, 10, 11) over to v25p with the folder's own tools and judge each again with the SAME written rule:
   selection seeds 42, 43, 44, then seeds 49 and 50, which nobody has used. A repair that fails now is not accepted, whatever it did before.
3. The open places 3, 4, 5, 7, 9 and 12: one cause and at most two trials each, starting with the best idea the README leaves open. Write the expectation and
   the pass rule before each run. Allowed: drawing, joining nodes, waiting spots, lane links that the map or a document supports.
   Not allowed: a light, a light time, a lane or a banned turn without evidence. If the answer depends on something nobody knows (legal turn, lane use, light
   times), do not choose: run the plausible alternatives with city/micro/variants and report SENSITIVE, ROBUST or CANNOT TELL.
4. Place 1 again with its accepted drawing repair: left turn from 494966350 permissive, protected, prohibited (variants/place.json), now that cars do not overlap.
   Say which conclusions of variants/RESULTS.md stay and which change (write it in your README; do not edit variants/).
5. All accepted repairs together on one copy of v25p: file list accepted_v25p.json, one command that applies it, and a test that only the named junctions
   change (no road, lane, turn or light lost). Judge neighbours too: a repair must not move the jam next door.
Rules: never lower demand or raise capacity to get a pass; never remove cars; teleporting off; small copies only, one simulation at a time, no whole-city run.
More cars through is NOT a reason to accept something. Report failed trials in the same table as good ones, with the range over the seeds.
