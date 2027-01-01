# Self-review after the chief engineer's repairs

VERIFIED (source, tests and REPORT.md); SOFTWARE TEST, not city traffic.
No simulation has passed an exam; map v25p remains unaccepted.

| Requested repair | Review finding |
|---|---|
| 1: crossing holes | MAPPED junction polygons city-wide and internal lanes used in the recording are included. Geometry is losslessly compressed. Browser pixel assertion added. Unused turning paths are not shipped; junction areas remain. |
| 2: sixty unknowns | VERIFIED seed-2027 reservoir frozen before new labels. `UNKNOWN_REVIEW.md` gives the sixty raw cases and before/after tables. Eight queried neighbour modes, chosen successor lane space, parking state, entry age and walkers on the current edge were added. One repeat, exact positions/trips/lifts. |
| 2: no guessing | ASSUMED rules label recorded constraints. Recent entry, walkers or cars alongside alone do not identify a cause. Unknown stays unknown with a factual sentence. Room checks use the actual next connection, not other lanes. Dynamic future clearance and unique cause remain unknown. |
| 2: queue head | VERIFIED chains can cross a junction through a single blocked successor. Cycles/missing head evidence stay unknown. Head and blocking-car buttons remain. |
| 3: first view | ASSUMED centre around mapped Сүхбаатар street, six kilometres wide, peak time. Main roads wider; residential/service roads fade at wide zoom except occupied stopped roads. Ten queue markers and named buttons, at all zoom levels. |
| 4: closer | VERIFIED selection sets >=2.4 px/m, hence a 5 m car is >=12 px. Dark front and rear brake marks. Signal bars use recorded states; grey means missing state. Brake marks are a speed-based display rule, not recorded lamp bits. |
| 5: space | CSS uses remaining viewport height; controls mostly outside the map. Browser available-height assertion added. Actual layout still needs the chief engineer's browser. |
| 6: words | Fixed texts and selected-car sentences made plainer; technical detail remains under How we know this. 08:00–09:30 clock is ASSUMED. Fixed-text Mongolian is machine-written, not checked, under 100 source lines; dynamic sentences remain English. |
| 7: tests | Hand-built cases cover each new label and non-causal observations. Browser tests retain timing/fps and add crossing pixel, queue list, 12 px car and available map height. No failed check is skipped. |

VERIFIED AGENTS scope: only city/view, city/micro/viewer and the requested root
report edited. No network/install/remote, sealed evidence, capacity change,
trip reduction, teleport repair or other-process termination. One city replay,
one thread, memory checked; completed pieces saved; unchanged pass rule in
CITY_PLAN.md. Files stay under the owned size budget; test scratch is removed
only from this round's directory. The old app and eleven recordings remain;
combined delivery recompresses their exact bytes, checked by tests.
UNKNOWN: no independent city validation; selected stop constraints are not
unique causal proofs. Nearby-edge walker count does not identify crossing
pedestrian conflicts. Browser results reported by the chief engineer apply to
the previous revision; this revision needs the delivered strict browser test.
VERIFIED .git remains read-only by AGENTS.md; runner owns the commit.
