# TASK: turns a car cannot make (tight turns back into another street)
Folder you may write in: `city/micro/network/tight_turns/` (new) and REPORT.md. Everything else is read only.

## Why
In the corrected Zaisan maps about 3 collisions per simulated morning remain, most at crossing `13912743044`. Cause seen by the chief engineer: our map lets an
eastbound car on `-1526720477~4` turn "left" into `1000000016535#1`, a service lane drawn 4.6 m beside the street and running back WEST. SUMO calls it a left turn
(direction letter l), but it is a U-turn inside 4.6 m. The car stops 1.7 m into the crossing and through cars on `1526814849~1 -> ~2` hit it.
Read first: `network/ring_rules/RESULTS.md`, `network/temporary_rules/README.md` (slip roads), `network/close_turn/`, `network/one_way/LOCKUPS.md`.

A rough count on v25p (reproduce it, do not trust it): about 2,166 passenger turns with a heading change of 150 degrees or more into ANOTHER street whose lane
starts less than 8 m to the side; about 416 of them used in `v25p/routes.rou.xml`, about 3,769 uses; 381 touch a trunk/primary/secondary/tertiary street.

## Do, in this order
1. PLAN.md before any simulated car: definitions, the numbers you assume, pass rules, expectation.
2. Inventory (one table, one row per lane-to-lane turn): position, both roads and classes, heading change, sideways and lengthwise distance between lane end and lane
   start, SUMO's own path length and smallest radius inside the crossing, SUMO's direction letter, light or not, number of modelled uses. Separate clearly:
   (a) true U-turns on the same street (direction t): count only, other studies own them; (b) turns back into another street; (c) ordinary sharp turns with room.
   Compare the smallest radius with what an ordinary car needs. A kerb-to-kerb turning circle of about 10-11 m is ASSUMED: say what changes with 9 and 12 m.
3. What each geometry does, in tiny isolated maps, NOT in the city: for a fixed random sample of 20 used turns of kind (b) plus the named case, let ONE turning car meet
   steady through traffic (several fixed gaps, 20 seeds). Measure: does its standing body reach into a through lane (compute it from car length, width and path, and
   check against SUMO's collision output), collisions, time to clear. Report numbers, not pictures. Control: the same crossing with no turning car must give 0 collisions.
4. Say which SUMO mechanism causes the collision (waiting place position, missing conflict entry, body outline not checked, something else). Prove it with the smallest
   example you can build from nothing (a pytest). Check the request table: does through lane `:13912743044_1_0` have the turning path among its foes?
5. Repairs to TRY, in the isolated maps only, none of them preferred beforehand: different waiting place; the turn kept but waiting before the crossing; the service
   lane's end moved to where it is drawn to cross the street (only if the map data support it). A turn may be listed as "cannot be driven in one move by an ordinary
   car" from geometry alone, but do NOT delete turns and do not build a city map: whether cars may or do make the move on the street is the owner's question.
   Never rank repairs by delay or flow. Same checks as in `network/close_pairs`-type work: no other turn, priority or road may change.
6. Every other place where the same mechanism can hit a main street: list with uses, sorted, as CSV. Mark UNKNOWN what is unknown.
7. README.md for a beginner (short, technical words explained), tests (each file about a minute at most), REPORT.md with exact commands and output.

## Limits
One simulation at a time, one thread, no city run. Another lane and a picture rendering share the computer. Keep files under 100 MB, results saved after each run.
Every result is a SOFTWARE TEST. Collisions in SUMO are a sign of a fault in the drawing, never a forecast of accidents.
