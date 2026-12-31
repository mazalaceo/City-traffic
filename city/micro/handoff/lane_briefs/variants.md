# Lane "variants": test unknown junction set-ups systematically
Folder you own: city/micro/variants/ (new). Large output: runs/ (ignored by git).
WHY. For most junctions nobody can tell us whether a left turn has its own arrow, is on give-way green, or is forbidden,
how lanes are split, who goes first at a merge, or how long the lights are. We must not pick the one that flows best.
We run ALL plausible ones on the same trips and report which conclusions change.
BUILD a tool: input = a SUMO net, a trip/route file, one junction id, a small JSON list of variants. Output = one net (and
light plan) per variant, matched runs, one table and a plain-language sensitivity report.
Variant kinds: left turn PROTECTED (own arrow, no conflicting green), PERMISSIVE (gives way on green), PROHIBITED (turn removed;
the cars that wanted it are rerouted from their origin to the same destination; none may disappear; cars with no other way are
counted and reported as "no route", never dropped silently); LANE USE (which lane may go where, same number of lanes);
MERGE PRIORITY (which arm gives way, or take turns); LIGHT TIMING (cycle and split, same movements; all-red 0 or 2 s).
RULES. Same trip ids, departures, origins, destinations and driver settings in every variant; same seeds (42, 43, 44). A test
proves it from the files. A changed light plan must pass city/micro/checks (no conflicting green arrows). Each variant changes only
the named thing: write the difference of the two nets to the report. Use the checks folder for stuck, choke, overlaps, accounting.
Study how city/micro/pilot/enebish/run.py (--merge) and network/junction_repair/repair.py change nets; reuse, do not copy.
SENSITIVITY REPORT: for each result (cars through per arm, waiting, mean trip time incl. unfinished cars, locked or not) give the
range over seeds inside a variant and between variants, and say ROBUST (every variant agrees beyond the seed range), SENSITIVE or
CANNOT TELL. Never print a "best" variant. State the ground: ASSUMED for all.
SHOW IT on (1) a small synthetic crossroads, in the tests; (2) place 1: junction cluster_6582117909_8838466512_8838466513
(47.90171, 106.89314) of the benchmark net, a cut-out of a few hundred metres, left turn from edge 494966350 to -49167393#2:
protected, permissive, prohibited. About 443 cars an hour want it. For PROHIBITED, route on the whole benchmark net, because the detour
leaves the cut-out. (3) If time allows, the corridor's three merge rules through the same tool, 25 % and 50 % of cars.
