# Reading a vehicle recording

A **ubtrace** is a list of recorded moments from SUMO. The viewer plays those moments on a map. It can also show queues, lights, turns and individual paths. Every run is a **SOFTWARE TEST**. Real traffic is unknown.

For the whole application, follow [the offline map instructions](../../view/README.md). For just one recording, run this command from the project root with your own input file.

```sh
python3 city/micro/viewer/make_page.py clip.json city/view/clip.html
```

Open the resulting HTML file in a browser. This standalone version contains its recording. Both versions use the same player and check the same input format.

## Optional additions to ubtrace version 1

Keep the fields in [the original format](../ARCHITECTURE.md). These additional entries go inside `meta` (information describing the run). No version change is needed. This fragment is an ASSUMED example.

```json
{
  "diagnostic": true,
  "run_version": "example 1",
  "share": 0.25,
  "jams": [
    {"second": 130.5, "x": -8.2, "y": 12, "reason": "ASSUMED example of a locked car"}
  ]
}
```

* `diagnostic` is true or false. True gives a permanent warning in the header. The map build treats old files without the field as diagnostic. The standalone command keeps the old general warning for an absent or false flag. Neither warning can be closed.
* `run_version` names the simulation or map revision. It is separate from the SUMO program version and the ubtrace file format version.
* `share` is a fraction of the model demand, between 0 and 1. For example 0.25 means 25%. Supply it only when the source establishes it. The app never changes trips.
* `jams` is a list of lock events. Give each car its own entry. Use seconds **since the first recorded moment**, from zero to the last sample, independent of the simulator start time `t0`. Use local map metres east and north for the front bumper centre. Car position lists use tenths of a metre. Divide those by ten to get event coordinates. Include a short reason and its evidence status.

## Jump and markers

ASSUMED display rules. The player counts a car as standing below 0.5 metres per second. A yellow ring means more than 120 seconds elapsed continuously since its first standing sample. Movement or a recording gap resets that clock. The car's total standing time and the waiting-time colour can include multiple stops.

With events, the jump pauses at the earliest event, rounded to the nearest recorded moment. An event exactly halfway between samples goes to the later one. Pink squares mark the events. The player matches the nearest standing front bumper within one metre and follows that car's position until it moves. An unmatched point is shown at its recorded coordinates for that step only.

With no events, the jump uses the first sample where any continuous stand exceeds 120 seconds. Pink squares identify the first such cars. Ties are shown together. Whether any car was locked is unknown. If neither kind of evidence exists the button stays hidden. Earlier time counts only with explicit recorded evidence in `initial_stand_s`. These markers do not establish a cause or replace the simulation's separate gridlock checks.

## Run totals

VERIFIED from `pilot_results.py` and `checks/accounting.py` for the two bundled pilots. The player keeps the totals supplied with the recording. The pilot counts every scheduled trip that never entered as outside, even if its start time was after the last simulated step. The separate SUMO waiting count includes only trips due by that step. The recording shows a short part of the run, so counting the cars visible on screen will not reproduce either total.

## Optional comparison fields

VERIFIED from `viewer.js`, `compare.js`, `make_page.py` and the Place 1 exporter.
A comparison uses the same ubtrace version 1 files as the single player.
Keep these fields inside `meta`.

* `schedule_sha256` is a fingerprint, a 64-character lowercase hexadecimal string
  calculated from the whole schedule. For each car use its exact string ID, scheduled
  departure in seconds as a Python float, first road ID and last road ID. Sort rows
  by ID. Encode `[seed, rows]` with Python `json.dumps` using `ensure_ascii=False`
  and `separators=(",", ":")`. Hash those UTF-8 bytes with SHA-256.
  Include everyone, even cars that never enter. A new route between the same endpoints
  is allowed. SHA-256 gives the same short identifier for identical input bytes.
  UTF-8 writes the text as bytes and hexadecimal uses digits and the letters a to f.
  The separate `trips_sha256` still describes the actual route file.
* `rule` names the ASSUMED alternative. To compare, supply both fields above, an
  integer `seed` and `t0` (the simulation second of the first sample). Each rule must
  be distinct. Include the place name or both coordinates. Place, coordinates,
  clock start, time window and sample spacing must agree.
  These checks rely on trusted exporters. The short clip cannot reconstruct a full schedule.
* `waiting_outside` holds one nonnegative count per step. Omit it if unknown.
  It counts cars due but still waiting to enter. A single full-run total cannot supply it.
* `focus_junction` selects the initial junction by ID on a comparison map.
  `warning` supplies specific diagnostic wording for the header.

An optional field on the **vehicle**, `initial_stand_s`, gives elapsed seconds already
spent continuously standing at the first sample of the clip. Only use earlier recorded
samples for this. Without it the clock starts at the first standing sample in the file.
ASSUMED display rule for both players. A moving sample resets the stop. The comparison
shows the longest current stop on any recorded road, including off-screen cars.
It uses the same 0.5 metres per second threshold and recorded speed precision as the
single player. The outside wait is separate. Between samples the comparison moves
cars smoothly and keeps the current counts until the next sample.


## Learned morning additions

VERIFIED (`city/view/export_learned.py`, `verify_learned.py`, and the player).
`meta.learned` identifies the source cohort, run, place, mood, time window and
local-lift frequency. `context` and `description` show the evidence and two
plain viewing sentences above the map. `view_bounds` supplies the initial
local map rectangle. The permanent warning remains visible when scrolling.
The bundled player loads its local manifest to find the other morning.
Standalone pages keep the same warning and evidence even without that list.

VERIFIED (source and replay SUMO logs). Learned `jams` entries add `vehicle`
(the original car ID) and `lift_second` (removal time relative to the first
sample). Their required `second`, `x`, and `y` mark the preceding recorded
sample. The reason states this one-second offset. Matching uses that exact
car ID as well as the standing-position check. No cause is inferred.

VERIFIED (recorded local-area gaps). A car may leave the recorded roads and
return. `recording_gap: true` on a later segment allows the player to follow
the same original ID without saying SUMO teleported it. The continuous-stop
clock still resets at each gap. `after_teleport` retains its original meaning.

VERIFIED (the unchanged `compare.js` check). The supplied jam/calm pairs have
different seeds and schedule fingerprints, so synchronized playback refuses
them. A button in each paired player opens the other recording at the same
time of day. No comparison check was relaxed. All clips are SOFTWARE TESTS;
map v25p remains not accepted and real traffic remains unknown.


VERIFIED (current test results in `city/view/.work/tests-complete.log`). Node
logic passes at 390 and 1280 pixels. Three browser tests fail at Chromium
startup because a required operation is denied by the environment. No browser
screenshots were produced or inspected; real layout and touch checks remain
unfinished. The independent packed-recording check passes for all five new
clips. No simulation has passed a traffic exam.
