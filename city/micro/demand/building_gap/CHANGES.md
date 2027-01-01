# What evidence could justify a change?

VERIFIED input coverage is in evidence/source_coverage.json. Road, place and
restriction tags below are MAPPED (OpenStreetMap), not field verification.
All outcome comparisons are SOFTWARE TESTS; no simulation has passed an exam.
ASSUMED proposals below remain subject to review. No repair is implemented.

| Candidate | Evidence actually supplied | What would justify changing something | What must stay unchanged |
|---|---|---|---|
| a. Distance and turns | VERIFIED learned route edges, legal passenger turns and positions; MAPPED one-way and turn restrictions in source roads/relations | Correct a demonstrable conversion error using the particular way/relation and unchanged surrounding connectivity; otherwise obtain access/turn observations | Do not shorten a real trip, remove a legal turn, raise speed or choose a route because the resulting delay is smaller |
| b. Small streets and minor entries | MAPPED road class, some lane/speed/turn tags; VERIFIED generated priorities and lane connections | Match legal access, width, lane use and give-way control to specific mapped evidence; unknown control needs photographs or a visit before choosing it | Do not promote a small street, add capacity or give it priority because the model queues there; missing tags are unknown |
| c. Main-junction load | VERIFIED distinct planned route cars and SUMO waiting; MAPPED main-road alignments | A training-only demand refit after the access model and map are frozen; or a separately evidenced map correction | Trip total, capacity and signal time cannot be tuned to erase the increased load; retain D as development reference and N as experiment |
| d. End locations and entry queues | VERIFIED supplied positions and insertion delays; MAPPED 1,346 parking amenities and 415 explicit parking tags among places | Use a parking entrance, legal driveway, gate or building access path only when its geometry and car permissions are supported; match operating status and direction | A parking polygon is not an entrance, its area is not a measured trip count, and nearest higher-class road is not automatically lawful access; no endpoint relocation selected for less congestion |
| e. Crossing/short-link/U-turn faults | VERIFIED generated under-5 m pieces, source route U-turns and permitted adjacency; MAPPED divided-road geometry, 130 restriction tags in relations, four gate tags in supplied main-road extract | Trace a specific missing/incorrect street, turn, layer or barrier through original geometry and access tags; missing streets need an independent mapped or field source; preserve every unrelated lane, movement and lamp state | Do not invent a crossing, join signal gates, close a used link or lengthen a genuinely short road; prior short_links ROOM/JOINED failures remain failures |
| f. Time in the hour | VERIFIED exact per-car departure schedule, source event times and five-minute edge output | Change the departure shape only with TRAINING time-profile evidence, conserving the full hour's trips and validating at the same observation intervals | Never move departures outside the observation window, smooth a peak for flow, or treat scheduled departure as arrival at a remote junction |

VERIFIED (source_coverage.json): 415,996 supplied building rows include
314,040 missing subtypes, 314,271 missing classes and 412,146 missing floor
counts. The place extract has no explicit entrance tags. Its 112 barrier
tags and the main-road extract's four gate tags do not establish access to
each sampled building. The main-road road extract is not a complete local
street inventory; the absence of a local street there cannot prove it is
missing in reality. MAPPED gates may be open, restricted or mislocated.

VERIFIED (network/streets/trip_ends.py): building weights use footprint,
assumed floor counts and place-type coefficients, then spread ends over
nearby street length with fallback. The original minimum street length is
5 m; positions can lie 0.1 m from an end. This is not a database of actual
building doors. VERIFIED (network/streets/local_streets.py and
street_rules.py): private/closed roads and selected parking aisles/driveways
are screened, barriers can split roads, and service can be relabelled as
residential during conversion. Therefore final road class alone cannot
recover genuine parking access. Parking remains useful evidence to review,
not a licence to connect every building to the nearest major street.

ASSUMED evidence-led refinements: a recorded garage, school or office class
can justify reviewing eligibility or trip purpose; it does not establish
occupancy, trips per square metre, or a missing floor count. Use recorded
floors where reliable and preserve explicit sensitivity cases for unknowns.
The building file's provenance is unknown; recorded classes are not field
verification. MAPPED status is reserved for the named OpenStreetMap inputs.
An initial U-turn can arise from sampling one direction of a two-way street.
Constrain that choice only when mapped access, a one-way rule or supported
gate/entrance geometry establishes a direction. Do not delete U-turns or
choose the faster departure direction merely because lifts then decrease.

VERIFIED (network/jams3/RESULTS.md and network/short_links/RESULTS.md): the
previous isolated turns worked alone, while interacting short-link and light
failures remain unresolved. Those source results reject a simple missing
path explanation at the studied sites. They do not establish actual street
priority, width, a legal protected left turn, or a compliant city repair.
UNKNOWN: exact lift positions along external lanes, missing local connections,
occupied floors, trip purposes, parking visits, true signal timings and real
gap acceptance. None is filled in from the amount of simulated congestion.
