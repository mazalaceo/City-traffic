# Lane "ends": where trips start and end, justified from data
Folder you own: city/micro/demand/ (new).
WHY. The new map starts trips at buildings; the frozen map started them on about 440 main-road pieces. The building rule overloads two
junctions on the new map, but that is NOT a reason to change it. We want the rule that the data supports, with its uncertainty.
Total trips (87,841) and the zone-to-zone table are fixed. Only the place inside a zone may differ.
1. Read network/streets/trip_ends.py and working_v2/README.md. List every assumption in the present rule (home weight by building, destination weight,
   150 m spread, street choice, trips spread over the hour) and which data support it.
2. Build 3 or 4 plausible alternatives, all from data in /home/lane/data (buildings with area, floors and class; places; road classes): e.g. floor area
   against footprint, apartment blocks against ger/house districts, destinations by kind of place, ends on side streets against service roads. Missing floors or
   classes: state how many, and treat as unknown with a range.
3. Measure WITHOUT simulation how much they differ: ends per street and per 500 m square, distance moved, and cars wanted at the 20 busiest junctions with quickest
   empty-road routes (say plainly that such routes exaggerate). Give for each junction the range over the alternatives and over 5 random draws.
4. Checks as tests: totals per zone pair identical in all; every trip has a route; no end on a motorway-like road, bridge, ramp or inside a junction; same seed, same result.
5. Conclude which junction loads are robust to the rule and which are not. Do not recommend a rule because it relieves a junction.
Zones: city/data/zones.csv. The generator of the frozen trips is not in the repository; work from the trips themselves.
