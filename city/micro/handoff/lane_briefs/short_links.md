# Lane "short_links": draw close junctions so that the road between them exists again
Folder you own: city/micro/network/short_links/ (new). Everything else is read only.
WHY. At two places on Их тойруу cars lock inside junctions after learning (city/micro/network/jams3/RESULTS.md, read its summary). The roads between the junctions are 0.2 m in our map, although
the junction centres are 23.3 m (1653176512 - 200778676, `356298468` both ways) and 20.7 and 9.8 m (cluster_1054352853_... - 8708814705 - 8708814706, `226346896#1`, `159026667#2`) apart:
the converter drew the junction areas so large that they swallow the road. This is our drawing, not the street. Read network/split_crossings/{PLAN,RESULTS}.md: the same fault at crossings
WITHOUT lights, and patch.py there, which changes chosen places and proves that every other byte of the map stays. A plain netconvert rebuild of the city changes right of way at 58 turns: never use one.
BUILD, for /home/lane/data/v25p
1. A list of all roads under 5 m between two junctions of which at least one touches a main road (secondary or higher): drawn length, distance of the centres, lights, lanes, cars per morning in the
   learned N routes, lifts within 50 m in the 30 untouched N mornings. Which share of all lifts do they have? (A link, not a proof.)
2. For the two places TWO drawings, both plausible, neither chosen because traffic flows better:
   ROOM: junction areas no larger than the crossing streets need, from mapped lane counts and the lane width in the map, so the road between gets the length that is left. If that is too short for one
         car (7.5 m with gap) say so: then ROOM does not exist there.
   JOINED: one junction; no place to wait between. Turns, lanes and right of way equal to the two-step paths of today; the same light programme, state for state, for the movements it controls now.
   Everything ASSUMED labelled. No added lanes, turns, green time or speed.
3. Patched city maps for both drawings. Prove: outside the places nothing changes, byte for byte; no conflict in the light (two crossing movements green with equal priority); each old path still exists;
   overlaps not worse (checks in city/micro/checks); SUMO loads without new warnings; every learned route can be translated, with the number of changed cars.
4. Tests written down BEFORE running (PLAN.md, with expectation): one car on each path, 3 seeds; then a cut-out of each place with its learned demand and departure times, 5 mornings x 3 seeds, all three
   drawings. First check that the cut-out of TODAY's map jams at all as in the city runs; if not, say that it cannot judge and stop there.
   Measures: lifts, cars standing 300 s anywhere, delay with lower and upper bound, not finished. No verdict "better map"; the city test is done by the chief engineer.
A road that is short in reality stays short. Report what reality would have to look like for each drawing, and what a photo or a visit would settle.
REPORT.md: at most 120 lines. Evidence kept: under 2 MB. .git is read only for you on purpose; the runner commits.
