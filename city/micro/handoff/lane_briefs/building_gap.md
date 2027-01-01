# Lane "building_gap": why do trips from buildings lift 4-6 times as many cars?
Folder you own: city/micro/demand/building_gap/ (new). Everything else is read only.
WHAT WE KNOW (learn/results_v25p/README.md): same map v25p, same cars and departure times; trips that start and end at buildings (N) lift 5.7 (2.9-12.0) and 4.2 (2.0-12.7) times as many cars as trips that start and end on main roads (D).
Average delay 192-194 s against 120-122 s. The demand was calibrated with main-road ends. Nobody knows which is closer to reality: real trips do start at buildings. Owner: DECISIONS.md point 4.
READ: demand/README.md and FINDINGS.md, network/streets/trip_ends.py, network/jams3/RESULTS.md, network/split_crossings/RESULTS.md, network/short_links/RESULTS.md.
Question 1, EXPLAIN. Take the difference apart with learned mornings (data/learned: N_s42, N_s7, D_s42, D_s7). Write PLAN.md first with the candidate causes and what each would show:
 a) more distance or more turns per trip; b) other streets used: length driven on small streets, number of junctions without light entered from the minor road; c) more cars on the same main junctions; d) where cars start and end: many on one short street,
 entering near a junction, queues at the start; e) faults of our map that only building trips touch (crossings of divided roads, short roads, missing streets, U-turns at the start); f) time in the hour. For each: size, both seeds, and share of lifts, standing delay and unfinished cars it can account for.
 Then a few controlled mixtures to separate causes: for example only starts from buildings, only ends from buildings, buildings but moved to the nearest street of the next higher class. Same cars and times. Fixed-route or few-morning tests are fine if labelled. At most 3 hours of computing,
 one simulation at a time, resumable. Say what is NOT explained.
Question 2, JUSTIFIED CHANGES. For each cause: what real evidence in our data supports changing something (OSM tags, mapped parking, gates, building type), what would be needed, and what must not be changed. Changing the number of trips is not allowed.
Question 3, RECALIBRATION DESIGN, no run. The static city model was fitted to training observations that you do not have and must not look for. Describe exactly how demand with building ends could be fitted again using TRAINING observations only: what is free, what is fixed, which quantities the fit compares, how over-fitting is seen,
 which script of city/scripts would change, what must be frozen first, and why an unopened new exam is needed afterwards. Mention the trap: main junctions get up to about 50 % more cars with building ends at the same number of trips.
README in plain words, tests, REPORT.md at most 120 lines; kept evidence under 2 MB.
