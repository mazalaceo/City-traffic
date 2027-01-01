# Whole-city recording: rule before selection or replay

ASSUMED selection rule (TASK.md). List exactly the fifteen D_s42 folders
day_016 through day_020, chance1000_16 through chance1000_20 and
chance2000_16 through chance2000_20. Sort by (number of logged vehicle lifts,
folder name); take index 7. Ties use the folder name, never the picture.
Use the complete supplied route file for that day, v25p, and every source
behaviour option. Retain the same output-device types. Record queries only;
never change a vehicle, road, signal, seed, demand or lift setting.

ASSUMED replay pass rule. Every tripinfo attribute except the device list
must match for every scheduled ID, and the entire ordered lift list (car,
reason, lane, time) must match. Missing, extra or unequal rows fail. Bind
completed outputs to input and recorder fingerprints. Save each completed
chunk immediately; an interrupted simulation restarts from zero, retaining
no claim of completion. A completed verified run can be reused only after
checking its fingerprints and outputs again.

ASSUMED expectation. Read-only simulator queries should repeat all trips
and lifts exactly. Failure blocks publication as a faithful replay. No
traffic improvement or causal comparison is expected from this single run.
Every result is a SOFTWARE TEST, not traffic in Ulaanbaatar; no exam passed.

ASSUMED recording choices. Positions every two simulation seconds, stop
queries every five seconds for every car continuously below 0.1 m/s for
more than ten seconds, including pending departures. Follow close standing
leaders at the same instant. A conflicting-car query alone is insufficient
to establish a cause. Preserve raw evidence for review; unresolved causes
remain unknown. Measure midpoint interpolation error against intervening
one-second positions, including a separate count of excluded discontinuities.

ASSUMED delivery checks. Package <=60,000,000 bytes; small district sample
<=2,000,000 bytes and five minutes. File scripts load pieces on demand.
Require first city drawing within three seconds and >=20 frames/second
with 6,000 cars in a browser when available. If browser startup is blocked,
run Node logic checks and supply the same browser test for review. Test
known small simulator cases and independently audit >=20 city cars from
saved raw queries. Keep every existing viewer check. Phone width: 390 px.

## Chief engineer repair replay plan
ASSUMED: one additional recording only, identical median morning and all original
behaviour/output-device options. Expect all trip attributes, ordered lifts and
position-piece hashes to match the saved recording. Reject any mismatch. New
read-only facts: downstream free space/tail, side neighbours, stop state, age,
walkers nearby. Fixed seed 2027 reservoir selects sixty formerly unknown
observations before any new labels. No category from proximity alone.
