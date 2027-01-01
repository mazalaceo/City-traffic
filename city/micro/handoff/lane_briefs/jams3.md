# Lane "jams3": how do three remaining jams begin?
Folder you own: city/micro/network/jams3/ (new). This is a diagnosis. Change no map.
WHY. Drivers learned for 20 mornings on the new map. Most remaining lifts (SUMO lifts a car that stood 300 s) come from a few places.
A colleague began; the partial scripts and lists are in /home/lane/data/jams_partial (where.txt: totals and first lifts; UNREVIEWED, check before use).
PLACES in /home/lane/data/v25p (old map for comparison: bench60; OpenStreetMap source: osm):
1. cluster_13131463703_13830563348_... (Чингэлтэйн өргөн чөлөө): lifts in every N morning; almost always lane 198680844#1~6_1, reason yield. Looks like a fixed fault.
2. Two lights close together on Их тойруу at Самбуугийн: 1653176512 and 200778676. Jams begin with cars standing INSIDE the junctions. Worst place of the old map too.
3. cluster_1054352853_200778875_2351898127_2351898128 (Залуучуудын / Их тойруу) with 8708814705 and 8708814706 beside it: 159026667#2_1 (yield) is among the first lifts in
   13 of 16 jams, 226346896#1_0 (wrong lane) in 7.
FOR EACH PLACE
a. Facts of the map: lanes, turns per lane, right of way, light programme, lengths of the short roads between the junctions. Mark each MAPPED, OUR CHOICE or UNKNOWN.
b. How a jam begins: at least three bad and three good mornings. Which car stands first, what does it wait for, what blocks that? Repeat the run exactly (same map, routes, seed,
   options; prove it by equal lift times in the log), record only the area and a short window.
c. Demand of each turn in the learned routes against what it can carry. Say so if demand is simply too high.
d. Possible causes, each with one cheap test that could show it WRONG. Write the expected result of each test BEFORE running it (PLAN.md). Run the cheap ones (cut-out or short window).
Propose no change that raises capacity without mapped evidence. Separate observation from guess. Results in RESULTS.md, one short part per place, with a summary for a beginner.
