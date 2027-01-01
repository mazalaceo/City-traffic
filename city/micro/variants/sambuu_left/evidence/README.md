# Kept evidence

VERIFIED (study.py): source.local.xml is an exact geometric cut of the supplied
v25p map; only outer road ends become boundaries. It is also the small fixture
used by pytest. build.json fingerprints the full source and every case.
*.patch.json lists the permitted city map replacements; unlisted decompressed
XML bytes are checked for identity after saving the result.

VERIFIED SOFTWARE TEST records: local_*.json and city_*.json contain commands,
inputs, metrics, check results and fingerprints of discarded raw outputs.
runs.csv is a compact index. routes_*.json records the unchanged schedule,
assigned detours and net added visits at neighbouring nodes. These are route
assignments, not observed traffic counts. reproduction.json is the declared
cut-out gate. place.svg shows model lanes and names, with north upward.

ASSUMED: all alternative timing, map-speed delay reference, routing tastes
and thresholds are explained in ../README.md and ../PLAN.md. Actual signs,
signal program, waiting position and clearance adequacy remain UNKNOWN.
No simulation is a measurement of traffic in Ulaanbaatar or an exam pass.

VERIFIED (audit.py and pytest): isolation.json summarises 207 one-car trials
at three seeds for the four distinct programs. All finished, with no lift
or collision. restore.json records exact city/local map recreation; gzip_headers.json
preserves packing timestamps. neighbours.json names the boundary nodes used
in load tables. resource_stop.json records the actual memory refusal and
fresh start; admission.json records why the next full block was not admitted.
prepared.json fingerprints the last routes checked in a separate process.
