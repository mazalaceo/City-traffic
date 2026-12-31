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

With no events, the jump uses the first sample where any continuous stand exceeds 120 seconds. Pink squares identify the first such cars. Ties are shown together. Whether any car was locked is unknown. If neither kind of evidence exists the button stays hidden. No time before the recording is inferred. These markers do not establish a cause or replace the simulation's separate gridlock checks.

## Run totals

VERIFIED from `pilot_results.py` and `checks/accounting.py` for the two bundled pilots. The player keeps the totals supplied with the recording. The pilot counts every scheduled trip that never entered as outside, even if its start time was after the last simulated step. The separate SUMO waiting count includes only trips due by that step. The recording shows a short part of the run, so counting the cars visible on screen will not reproduce either total.
