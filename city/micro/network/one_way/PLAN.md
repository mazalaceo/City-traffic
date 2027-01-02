# Rules written before comparison

ASSUMED software gates, fixed before runs:
1. Only the listed reverse ring roads and their movements may disappear. Every
   other external road must match the source bytes. All retained movements must
   match, except necessary light link renumbering. Conflict tables lose only
   removed rows and columns. SUMO must add no load warnings relative to source.
2. Every input trip id and departure survives. Report each moved end separately.
3. One-car runs must complete the legal ring; removed direction must be refused.
   Report strongly connected components and every loss of nearby reachability.
4. Cut-outs keep whole intersecting edges and their junctions (a stated boundary
   envelope, not a claim of exact geometric clipping). No demand scaling by
   duplicating a learned 30% morning. Use full assigned routes for 100%.
5. Ten learning mornings for each map/share, then five paired evaluation seeds.
   Learning and evaluation are separate. Every run is serial, one thread, at most
   1200 wall seconds; sufficient memory is checked. Finished runs are saved.
6. Same cars, departures and seeds per comparison. No cars silently dropped.
   No collisions, lifts or missing accounting allowed for a clean software gate.
   Congestion and unfinished cars are reported and cannot justify removing a fix.
   Five seeds do not meet the owner's twenty-morning admission requirement.
7. Waiting to enter (departDelay) and delay on road (timeLoss) stay separate.
   Count each car stopped 300 consecutive seconds once, including later recovery.
   No teleports as a repair: disable lifting equally in all cut-out runs, and
   measure standstill directly; report lifts as zero only if actually measured.

ASSUMED expectations: removing illegal directions changes routes and may increase
travel and entrance waits; no prediction of a traffic benefit. Keeping fewer lanes
than OSM may limit flow. Full demand may leave queues at the study boundary.
An invented new street should be routable only through the explicit allowed turns.
Real street proposal, street lane allocation, convergence and outside queue
feedback remain UNKNOWN. Source maps and every sealed input stay untouched.

ASSUMED performance check, before trying another trace format or reader: keep the
same map, cars, departures, step, options and seed. Expect identical tripinfo,
per-car routes, consecutive stops, recoveries and minute queues. Only output
serialization and its reader may change. Validate on the invented example and a
saved full-demand morning. Keep one worker. Reject any change that cannot prove
those equalities; no traffic result or gate is relaxed to gain speed.

TASK3 supersedes the large-area 100% study: preserve it as a null result and run
no further 100% mornings there. South boundary is 200 m north of bridge centre.
ASSUMED boundary conditions and the pre-existing chief/south/PLAN.md remain.
Before these revised runs: expect wide to usually drain; before may lock up.
Keep every supplied visit, same departure, and project reshaped ends exactly.
Ten learning mornings per map, then paired seeds 7201..7220 (TASK3 replaces the
five seeds of the supplied plan). Gate: at least 95% of cars due before 09:00
finish by the fixed end. Always show entry wait separately from road delay.
Learning trajectories are now required for lock-up diagnosis; minimal id, lane,
speed and x/y output only, never a proposed-street run. No geometry/rule repair.
Candidate wait cycles are hypotheses, not proof of SUMO's actual blocking links.
