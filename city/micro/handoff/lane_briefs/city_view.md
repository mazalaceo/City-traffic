# Lane "city_view": explore the whole city, choose a car, see why it stands
Folders you own: city/view/ and city/micro/viewer/. Everything else is read only.
GOAL of the owner (beginner in programming, lives in the city): look at the whole city, zoom in anywhere, click a car, follow its trip, see jams, and understand WHY a car stands. This is the first version of that; the existing app and its 11 recordings keep working.
READ: both READMEs, network/jams3/probe.cpp and replay.py (libsumo program that records leader, blocking cars, next light), DECISIONS.md point 6.
1. Recorder: one whole learned morning at 30 %, map v25p, D demand (main-road ends = development reference). Choose the run by a rule written first: of the 15 D_s42 runs the one with the middle number of lifts. The traffic must be identical to the original (every trip and lift).
   Positions often enough to look smooth after interpolation (say how often and the error), lane and junction, speed.
   For every car standing longer than 10 s the REASON each few seconds, from the simulator, not guessed: red light / car ahead stands (then follow the chain to the first car and give ITS reason) / gives way to other cars (which) / no room behind the junction / needs another lane / waiting to enter / unknown. Unknown is an honest answer: show its share.
   Check the reasons on made-up small cases with a known answer and on at least 20 cars of the city by their raw data.
2. Page: works from file:// offline and on a phone (390 px). Roads of the whole city; zoomed out: streets coloured by speed or standing cars; zoomed in: single cars with their true size. Time slider, play, speed. Search by car number, "take me to a random car", "biggest queue now", "longest wait now".
   Click a car: follow it; its whole trip on the map (driven / still to come), start, end, planned time, delay so far, standing now and since when, and the reason in one plain sentence with a link that jumps to the car or light that causes it. Plain English, no technical tags on screen; street names in Mongolian.
   Always visible: "UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic", "30 % of the cars", "map not accepted yet".
3. Data in pieces, loaded when needed (script files, since file:// forbids fetch). Whole package at most 60 MB; first picture within 3 s on a normal laptop; at least 20 pictures per second with 6,000 cars driving. Measure in the browser if it starts here; if it does not start, test the logic with node, say so, and deliver a test that the chief engineer runs.
   Large generated files do NOT go into git: put them in city/view/.work/city/ and a small sample (one district, 5 minutes, under 2 MB) into the folder for the tests.
4. Keep the code readable for a learner: small files, one job each, short comments. README: how it works, how to make a recording, limits.
REPORT.md at most 120 lines.
