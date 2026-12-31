# Lane "app": bring the vehicle simulation into the existing application
Folders you own: city/view/ and city/micro/viewer/.
WHY. The owner has an older page (city/view/index.html: whole city, dots along model routes, menu of projects, tap a road) and a
newer viewer (city/micro/viewer: every simulated car at one junction or corridor, from real simulation output). They should be
one application. Keep ALL functions of the older page.
BUILD
1. In the older page, a clear switch "Whole city (model)" / "Vehicle simulation (diagnostic)". The second lists the available recordings
   with place, version, share of the cars, seed, and marks them on the map; choosing one opens the vehicle viewer. It must work by opening
   the files from disk (file://), without a server, on a phone too. No outside scripts, fonts or map tiles. Recordings are separate files
   listed in a small manifest, so the main page does not grow; a missing recording gives a friendly message.
2. In the vehicle viewer: a permanent label for diagnostic runs: "UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic. Jams may be
   artificial." driven by the recording's metadata; it cannot be closed. For jammed runs a "jump to the first jam" button and a marker on cars
   standing for more than 2 minutes and on the first locked cars, computed from the recording itself or from an optional list
   (second, x, y, reason) in the metadata. Add it to the format as an OPTIONAL field; old recordings must still open.
3. A build command that puts page, viewer and recordings in one folder, and a README a beginner can follow.
city/view/index.html is generated (city/scripts/export_view.py from template.html, slow, and needs files you may not have). Do not run the model: change
template.html and re-insert the data already inside index.html with a small script; test that the data block is byte-identical.
Test recordings: make small ones with city/micro/pilot/ikh_mongol or central_post (see their READMEs). Browser for tests: node with playwright and
the browser at /opt/pw-browsers if you can read it; otherwise test the page logic in node and say so. Check a phone width of 390 px.
