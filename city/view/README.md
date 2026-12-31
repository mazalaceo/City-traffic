# Ulaanbaatar offline map

## Open it

Open `index.html` in a browser. On a phone, copy the **whole folder** first. If you received a zip, extract it. Use a browser that can open local HTML with neighbouring scripts. A file preview may only show a still page. The address should start with `file://`. You can go offline.

1. **Whole city (model)** starts with dots on routes. Pick a project, tap a road for its numbers, or choose **What changes**. Use **About** for the model's limits. Each dot represents several trips.
2. **Vehicle simulation (diagnostic)** pauses the city clock. Tap a numbered pin or the matching recording. Drag to move, pinch or use + and − to zoom. **Reset** brings all pins back. A pin with a plus count points to several recordings at the same location. Pick one from the list.
3. In the recording, tap a car to follow it. Drag the time slider or use **Step on**. Try **Jump to the first jam** in Ikh Mongol. **Back to recordings** returns to the map. Switch to the city to resume with your previous project, controls and zoom.
4. If a recording is missing, copy the folder again. Each file belongs with the manifest from the same build.

**SOFTWARE TEST**. No vehicle simulation here has passed an exam. The city model's checks in About apply only to that older model. A long stop may be caused by a light or by a simulation fault. The street situation is unknown.

## Make a copy to share

From the project root (the folder containing `city`), run

```sh
python3 city/view/build.py city/view/.work/offline
```

Open `city/view/.work/offline/index.html`. This command uses Python's standard library. It copies the bundled recordings and rebuilds both pages. To refresh the checked-in pages after editing the templates, use `python3 city/view/build.py city/view`. Keep the existing `index.html` as the source of the frozen city data. The script inserts the entire data script into the template unchanged. It never runs the city model.

To build a **different collection**, supply one or more ubtrace files after a fresh output folder. For example, if your recording is named `clip.json`, run

```sh
python3 city/view/build.py city/view/.work/my-map clip.json
```

A ubtrace is the simulator's recording of car positions and lights. Use trusted inputs and keep the generated files together. The manifest (`manifest.js`) is a small list of recordings. The browser reads only the selected `recording-*.js` file, using a local script because browsers can block ordinary file reads. `viewer.html` is the shared player. Leave the filenames unchanged.

Each build replaces the list. It prepares all files in a temporary folder first. If an input is missing or invalid, correct the input and rerun the command. The old copy is still there. Use a new folder to avoid leaving old files in a copy you share.

## Reading the list

VERIFIED from the pilot commands and seed 42 ubtrace metadata . The included Ikh Mongol and Central Post clips use SUMO 1.29.0 and the pilot code at revision `3206136`. The **seed** fixes the simulator's random choices. **100%** means all demand from that junction's own input model. The clips cover five minutes and one minute respectively. The reported run totals cover the pilots' full runs. The map uses the locations in the recordings and the city map's conversion from latitude and longitude to metres.

ASSUMED demand comes from model estimates. See **What is real here?** inside each recording for the original VERIFIED sources, MAPPED OpenStreetMap details, REPORTED citywide statements and ASSUMED settings. See [the recording format](../micro/viewer/README.md) for optional fields. **Recording 3, the corridor (added in review).** Half of the cars, seed 44, minutes 08:49 to 09:09. It shows a FAILURE of the
simulation: three cars block each other inside a junction for good, and queues then fill the roads behind them. With the same map and
half of the cars, seeds 42 and 43 did not lock. To make it again, see `../micro/pilot/enebish/diagnostic_clip.py`.

Without coordinates a recording stays in the list only. Unknown shares and versions stay unknown.

## Test from the project root

Use the project environment with Python, SUMO, pytest, Node and Playwright. Playwright drives the browser including a 390 px touch screen. Run one test process at a time.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python3 -m pytest -q -p no:cacheprovider city/view city/micro/viewer/tests
```

If Chromium cannot start, the Node logic test can also run on its own. It loads the built scripts and supplies stand-ins for the screen and buttons. It checks calculations and drawing commands at both widths. It cannot check the actual layout or taps.

```sh
python3 -m pytest -q -s -p no:cacheprovider city/view/test_app.py::test_node_logic
```
