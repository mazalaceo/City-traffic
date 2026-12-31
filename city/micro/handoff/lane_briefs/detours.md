# Lane "detours": why are trips from buildings so indirect?
Folder you own: city/micro/network/detours/ (new). Nothing else.
Read network/working_v2/README.md first, then demand/README.md. Data: DATA = /home/lane/data; DATA/v25p (map, trips.xml, routes.rou.xml, old_to_new.json,
trip_ends.json), DATA/bench60 (frozen map and its trips), DATA/osm/roads.json and relations.json (OpenStreetMap as downloaded, with all tags).
WHY. Same car numbers, two sets of trip ends, on the SAME map v25p, 26,352 cars: from main-road ends the route is 1.06 times the straight line, from
buildings 1.19 times. Cars from buildings drive about 12 % more kilometres on main roads and the city test locks up far more (SOFTWARE TEST: 1,474 cars lifted
against 160, seed 42). Real cities do have detours. The question is which of ours are real (rivers, railway, one-way streets, fences) and which come from OUR map.
1. Recompute the two ratios yourself from the files. (The main-road ends: first and last road of the trips in DATA/bench60, translated with old_to_new.json.)
2. Split the extra distance per trip into parts that add up: small street at the start, small street at the end, going the wrong way first because a left turn or
   crossing is not possible where the small street meets the main road, turning round (U-turn, dead end, loop), and the rest. Show the split adds up to the total.
3. Find WHERE. Rank the places (street end x main road, or map gap) by extra car-kilometres over all 87,841 trips. A turn that is not in our map: compute the
   route again with only that turn added, in memory. Never write a changed map as a proposal.
4. For the top 40 places say what causes it, from the tags and the relations: MAPPED (one-way tag, turn restriction, median with separate carriageways, barrier,
   river, railway), or OUR CHOICE (the converter dropped the turn, street ends not joined, street cut at a scrap, access=private closed by our rule, missing
   piece between two mapped ends), or UNKNOWN. Give the way/node numbers so that a person can look at them. A quicker route is NOT evidence that a turn exists.
5. Trip ends: is a car put on the nearest road by straight line although the building is reached from another side? Count such trips, with examples.
6. Report how much of the extra kilometres is MAPPED, OUR CHOICE and UNKNOWN, with the range if unknowns go either way.
Deliver: scripts, places.csv, README.md (plain words, how to run), tests with small hand-made maps where the answer is known (one missing left turn, one-way
pair, dead end, river). No simulation is needed: this is only route calculation. Use one thread and keep memory under 3 GB.
Rules: do not propose adding a turn without a tag or document. Do not touch the number of trips. Report what you could not explain.
