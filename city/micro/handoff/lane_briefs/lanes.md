# Lane "lanes": forced lane changes on the new map
Folder you own: city/micro/network/lane_continuity/ (new).
The new map v24 fails one quality gate: 298 places where a car must change lane on a short road (benchmark: 68); list in
/home/lane/data/v24/forced_lane_changes.csv; the gate is in network/working_v2/gates.py. An earlier repair (extra lane paths) removed them but made traffic
lock more often: do not repeat it.
1. Classify all 298: caused by the source map's lane tags; by the converter's lane choice; by a new junction cutting one road; by a real narrowing. Count cars an hour
   planned over each (routes.rou.xml). Which 30 matter most?
2. For each cause propose a repair that changes only which lane leads where, never lane counts beyond the map's tags, never removes a legal turn. Build it for the 10 most used
   places as a tool that writes connection patches (netconvert, applied to a copy of the finished net).
3. Test each place as a cut-out: before and after, same cars, seeds 42, 43, 44: cars through per movement, stuck, choke, overlaps, blocked turns
   (city/micro/checks). Pass rule, fixed now: no movement loses more than 10 % in the mean of three seeds, no new lock, no new overlapping pair, and the forced change gone.
4. Report accepted and rejected places honestly. Do not touch v24 or working_v2.
