# Kept evidence — SOFTWARE TEST only

VERIFIED south_runs.csv/json.gz lists all 60 mornings, separate entry wait and
road loss, stand/recovery counts, bridge-edge users and the prewritten gate.
south_summary.json gives the 20-seed ranges per map. Per-car tables and minute
queues are in ignored work/one_way/south; no car id is omitted.

VERIFIED south_collisions.csv.gz lists every event by map, seed and place.
south_collision_places.json gives counts. south_overlap_review.json.gz records
inherited geometry and overlap candidates, not proven collision causes.
south_cycles.json.gz records candidate waiting components, actual positions,
stop-onset intervals and movements. Dependencies and body sizes are ASSUMED.
All per-run graph evidence remains in the work folder. lockup_example.png is a
model snapshot, not real traffic. Absence of a candidate is not proof of no lock.

large_area_null.json preserves the completed large-area before mornings and the
REPORTED wide range from TASK3; no further large-demand comparison was run.
Earlier map and projection proofs remain historical evidence. The place of the planned street is not published.
The first 30 invalid entry-clock runs remain excluded. No simulation has passed
an exam, no proposal demand run was made, and no repair was made in TASK3.

VERIFIED audit_maps.json reproduces the original full one-way/wide hashes and
records a separate corrected proposal graft. That corrected geometry has NOT
been vehicle-tested; the historical proposal checks used different usable lengths.
inventory.json/rules.csv.gz now include signed size limits and horse/trolleybus
rules. Of 370 rows, 332 obedience answers remain UNKNOWN. AUDIT.md in the parent
folder compares every brief point and lists review fixes and outstanding limits.
