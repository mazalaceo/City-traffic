# Lane "mapgap": why does the new map jam more than the frozen one with the SAME trips?
Folder you own: city/micro/network/mapgap/ (new). Nothing else.
Read network/working_v2/README.md (load test, gates, "forced lane changes"), checks/README.md. Data: DATA = /home/lane/data; DATA/bench60 (frozen map),
DATA/v25p (new map, old_to_new.json), DATA/osm (tags), DATA/load60/{control,map}_s{42,7} (logs, statistics and routes of the finished runs:
control = frozen map, map = v25p with the frozen trip ends; same car numbers and departures).
WHY. 30 % of the trips, cars lifted after standing 300 s (SOFTWARE TEST): frozen map 48 and 71, new map 160 and 152 (seeds 42, 7). The limit is 1.25 times
the frozen map. The trips are the same, so the difference is in the map or in the routes planned on it. Do NOT look at building trips: another study.
1. Recount both from the logs. Group lifts into jams (same place, same time) and find for each jam the FIRST car that stood and why (yield, wrong lane, jam ahead).
   Later cars in the same queue are consequences, not causes.
2. For the jams of the new map: does the same junction jam on the frozen map? Compare the junction on both maps: arms, lanes, turns per lane, light plan and
   times, who gives way, lengths of the last pieces before the stop line, speeds. List every difference and say which step made it (merge, street cut,
   added light, lane path, speed rule), MAPPED, ASSUMED or UNKNOWN.
3. Split the gap: (a) the frozen map's routes driven on the new map as they are (translate them; say how many cannot be translated and why) against (b) new
   routes planned on the new map. Small area or 30 % runs as RULES allow, seeds 42 and 7. This tells map from route choice.
4. For the three jams that lift most cars: cut out a small area (city/micro/corridor or variants show how), the same cars, both maps, seeds 42, 43, 44, no
   teleporting. Change ONE difference at a time back to the frozen map's version. Write the expectation and pass rule before each run. A difference that
   removes the jam is a CAUSE; it is not automatically a mistake: the new version may be the true one. Say what evidence would decide.
5. Rank the causes by lifted cars explained, both seeds, and say how much stays unexplained.
Deliver: scripts, a table of differences (CSV), README.md, FINDINGS.md with a plain summary first, tests on small hand-made examples (first car of a jam found
correctly; two jams not joined; one difference restored and nothing else changed).
Rules: diagnosis only. Do not propose the version that flows better because it flows better. No change of demand, lights, lanes or turns without a source.
