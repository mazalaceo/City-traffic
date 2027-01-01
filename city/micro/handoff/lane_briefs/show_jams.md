# Lane "show_jams": let the owner watch the remaining jams begin
Folders you own: city/view/ and city/micro/viewer/. Everything else is read only.
WHY. The owner is learning to code and wants to see the simulation, its failures included. The app in city/view shows recordings of older runs. Add the newest: learned mornings on v25p.
Read city/view/README.md, city/micro/viewer/README.md, export_place.py and verify_place.py first; use what exists.
1. Three new recordings, each under 3 MB and 6-12 minutes long, from learned N mornings (/home/lane/data/learned, map v25p): Чингэлтэйн өргөн чөлөө (cluster_13131463703_...);
   Их тойруу at Самбуугийн (1653176512 and 200778676); Их тойруу at Залуучуудын (cluster_1054352853_... with 8708814705 and 8708814706). Write the rule that chooses morning
   and time window BEFORE looking at the pictures, for example: the run with the median number of lifts among runs that jam there, from 5 minutes before the first car that is later lifted stops.
   Say on screen how many of the 15 runs jam there, so nobody thinks it is every morning.
2. Repeat the run exactly (same map, routes, seed, options; lift times equal to the log) and record only the area. Mark the lifted cars with the existing `jams` field.
3. For the second and third place also a calm morning at the same time of day, and offer the pair in the existing compare view if its fingerprint rule allows it. The rule must
   NOT be weakened: if other seeds or mornings are refused, show the two recordings one after the other and say why.
4. Each recording: permanent label "UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic", place name in Mongolian and English, what to look at in two plain sentences (only what the recording
   shows, no cause claimed), share of the cars (30 %), map v25p "not accepted".
5. All existing recordings and functions keep working offline from file:// and on a phone (390 px). Node tests and browser tests at 1280 and 390 px; look at the screenshots yourself.
   Keep the whole app under 15 MB.
