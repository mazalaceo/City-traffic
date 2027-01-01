# Rules fixed before comparison runs

**ASSUMED plan; all outcomes are SOFTWARE TESTS. No exam has been passed.**

## Inventory and drawing

List every normal directed edge shorter than 5 m whose endpoints differ and
of which at least one touches a secondary-or-higher road (including links).
Report lane lengths, centre distance, junction control, lane counts, each of
ten learned N route morning demands, and lift neighbourhood bounds in all
30 untouched N mornings. Include collision lifts, reject unknown log formats,
and report deduplicated union shares, not a sum of overlapping rows.

ROOM uses roadway widths in the map and its reference geometry. Construct the
smallest street-width envelope needed by all incident roads; intersect it
with each connector. Report distance left and converter-drawn length.
A direction must leave at least 7.5 m for a 5 m car and 2.5 m gap. Below this
ROOM does not exist; do not type a larger length into the map. Expect the
9.8 m separation to leave too little room. Physical widths remain UNKNOWN.

JOINED composes present lane-to-lane paths across removed connectors. Compare
exact lane reachability, including paths that today require a lane change.
Retain every old signal gate state for state. No new green, lane, speed, turn
or relaxed priority is allowed. If consecutive gates have different phase
strings, do not silently replace two stop lines with one or move a red light
away. Record the incompatibility. Expect preserving all these constraints to
be difficult, especially at the shared Sambuu controller.

Use only a local converter drawing. Never rebuild the city. A city patch may
replace only site junctions, their internal paths/connections, and incident
road endpoints. All other source bytes, including ordering and whitespace,
must be identical. Light checks must find no crossing equal-priority greens;
all old paths must survive with no extra paths. Check speeds, lanes, permissions,
priority, programme states/durations/min/max and warning differences explicitly.
A rejected drawing cannot become a purported valid city map.

## One-car trials

For each distinct local edge path and each allowed first entry lane, one car
at a time, seeds 42, 7, 1042; allow 600 simulated seconds per car. Expect all
TODAY paths to finish, as the earlier diagnosis did. Pass requires every car
enters and finishes without lift, collision or 300 s standing. Keep teleporting
off, collision checking on, action warn. Run TODAY first; only eligible
repaired drawings may proceed. A failure is reported, never filtered out.

## Cut-out reproduction gate, then comparisons

For each site: learned N_s42 days 16-20, with SUMO seeds from each source
morning plus 0, 1000 and 2000. Keep all local visits and original scheduled
departures. Horizon is the source end, 5399 s if confirmed in its header.
First run all 15 TODAY tests at both sites. Expect boundary changes may
remove the city failures; do not assume reproduction.

Reproduction requires at least one local 300 s stop or lift AND the same
local route/lane failure category as a source city failure. A queue held only
at a cut boundary is insufficient. If TODAY does not reproduce at a site,
stop demand comparisons there and say the cut-out cannot judge. One event is
only a gate, never evidence for a repair. Do not select a different boundary,
morning family or entry time because it produces a desired answer.

Only after this gate and every structural check pass, run all eligible TODAY,
ROOM and JOINED versions on the same five mornings and three seeds. Tabulate
lifts, distinct cars standing 300 s anywhere, insertion waits, elapsed delay
lower/upper bounds and all not finished (including not inserted).
Use `city/micro/checks` signal and overlap checks unchanged. Require no
increase in overlap count or maximum depth in any matched run and no new SUMO
load warning. Failure blocks acceptance; INCONCLUSIVE is never PASS.
Report all 15 matched outcomes without picking favourable seeds. No verdict
of "better map" and no city-wide performance test; that belongs to review.

## Limits and reality

ROOM requires physically separate junctions, narrower conflict areas and room
for a whole car clear of both. JOINED requires one continuous conflict area,
no independent waiting pocket and signals controlling the composed movements.
Photos/visits must settle lane widths, stop lines, islands, turn markings,
signal heads and their simultaneous states. Neither drawing can settle that.

ASSUMED boundary fixed before runs: demand cut-outs keep junction centres
within 600 m of 1653176512 (Sambuu), or the named central cluster (Zaluu),
plus every incident road, as in the earlier cut-out tools. One-car tests keep
only the named site junctions and their incident roads. The 600 m radius is
not adjusted after observing outcomes. A crossing shared controller is kept
with its whole original programme; missing external detectors remain a
boundary limitation, never a reason to change green time.
