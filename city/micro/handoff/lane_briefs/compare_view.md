# Lane "compare_view": watch two assumed rules side by side
Folders you own: city/view/ and city/micro/viewer/. Nothing else.
Read both README.md files, city/micro/variants/README.md and RESULTS.md, city/micro/viewer's file format, and the design of the existing pages.
WHY. The owner is learning to code and wants to SEE the simulation, its failures included. For most junctions we do not know the real rule, so we run several.
Numbers in a table do not show what differs. Two recordings of the same cars under two rules, playing together, do.
1. COMPARE mode in the offline app (city/view): pick two or three recordings that belong together; they play on one clock, one slider, one zoom, side by side on a
   wide screen and stacked on a phone (390 px). Tapping a car follows the SAME car id in all of them; say clearly when it is not there. Show for each: cars inside,
   cars waiting outside (if the file has it), longest standing time now. No "winner", no green or red judgement, no ranking.
2. Recordings may be compared only if a shared fingerprint in the files proves the same trips, departures and seed (add optional fields to the format; old files must
   still open). Refuse and explain otherwise. Record what differs (the rule) and that it is ASSUMED.
3. Export the three alternatives of Place 1 (variants/examples.py place, DATA/bench, seed 42), the same six to ten minutes of each, chosen by a rule you write
   down BEFORE looking at the results, and put them into the app. Under 3 MB each. Note on screen: "UNVALIDATED DIAGNOSTIC SIMULATION - ASSUMED rules - cars still
   overlap at this junction". Place 1 is Энгельсийн / Үйлдвэрийн / Дунд голын гудамж (47.90171, 106.89314).
4. A short page "What we do not know yet" inside the app: the questions in micro/evidence/junction_facts.csv that are UNKNOWN, on the map as pins, each with what would
   settle it and what the alternatives showed so far (only results in variants/RESULTS.md, with their ranges and labels). Built from the files by build.py, never typed by hand.
5. It must stay one folder that opens offline from file:// on a phone, without network, and the existing pages and recordings must keep working.
Tests: node logic tests and Playwright at 1280 and 390 px (screenshots looked at by you, described in the report, not committed), old recordings still open, a mismatched pair
is refused, whole app under 15 MB. Plain language, technical words explained once. Label every number.
