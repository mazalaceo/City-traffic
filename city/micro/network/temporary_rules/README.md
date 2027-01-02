# Temporary traffic rules: did some become permanent in our simulation?

2 January 2027. Asked by the owner after the Zaisan ring: a one-way rule of 2023 was temporary, and we had treated it as today's rule.
**Nothing in the maps was changed because of this list.** A rule is changed only after evidence or a local person says what is true today.
Full list with sources: `register.csv` (17 rows). *Junction = crossing of streets. OpenStreetMap = the free public map our roads come from.*

## Short answer
- **One strong suspect is in our maps today:** the crossing by Khusug Trade on Ажилчны гудамж (row 4). In March 2023 it became a one-way loop
  "for a 21-day trial". Our maps still have the loop. In the full route table (87,841 modelled trips) 1,202 use the southbound part and 405 the
  northbound part, so a wrong rule here would matter.
- **The one-way Zaisan ring is not in our two main maps** (`bench60`, `v25p`). It was only in the side study `one_way/`, now marked outdated.
- **The opposite fault is possible too:** rules that were announced and never called temporary seem to be *missing* in our maps. Left turns from
  Peace Avenue were closed at seven crossings in August 2017 (row 6); our maps allow the left turn from the west at five of them. Also the
  Continental hotel crossing (row 9). They may have been lifted since: UNKNOWN.
- One short street by the Flower centre (row 7) may run the wrong way in our maps.
- The short closures for new asphalt in autumn 2024 left no trace that we found. No unfinished road piece is in our maps.

## Zaisan ring, south side (A) and west side: looked at separately
- January 2023: the whole ring became one-way, "for a 21-day trial" in the traffic centre's words.
- May 2023: still one-way by day. At night the WEST side (ХААИС crossing to the KFC crossing) and the north side turned round.
- 29 September 2023, opening of the new bridge: a traffic official still talks about cars that "circle the ring" ([ikon.mn](https://ikon.mn/n/2yxp)). A hint, not a rule.
- After that we found nothing with a date. OpenStreetMap still says one-way on all four sides, also on the two sides where the owner knows it is over,
  so it proves nothing about the other two.
- **Result: UNKNOWN.** That east and north are two-way again makes it likely that the whole ring is, but that is a guess, and both stay open cases.

## The same kind of fault as the illegal left turn: turns into slip roads
A slip road is the short lane beside a crossing for turning right. Our maps often also allow other turns into or out of it. `slip_turns.csv` lists 71 such
places within 120 m of a light; modelled cars use 41 of them. A hit is a place to check, not an error: some are normal joins.

## How we looked
1. Every street in our map data (1,921 pieces): tags with hours, "reversible", notes, construction. Only the Zaisan ring has one-way hours.
2. One-way streets with no street beside them for the other way (71 groups; Overture Maps data of December 2026). A street that lost one
   direction looks like this. Most are normal parts of divided roads or small yards.
3. News and the traffic centre's yearly reports of 2022 and 2023. Pages with vehicle counts were not opened.
4. For each place: which turns and directions `v25p` and `bench60` allow now.

## What this cannot show
- News tells when a rule starts, almost never when it ends. Only 11 announcements were found; there were surely more.
- OpenStreetMap's date is the date of *any* edit, not of the rule. Old yearly copies of the map would show when a rule came in; the site that keeps
  them (download.geofabrik.de) cuts our connection.
- Matching a news name to a crossing is our own reading where the list says ASSUMED.
- The static city model (the one that passed the exam, `city/results/exam.txt`) was not changed. Changing its roads needs new exam data.

## Also done: the illegal left turn at Zaisan bridge, in the full-city maps
Copies of both maps with only this turn closed: content fingerprints `5afbe274…` (v25p) and `894c1b5f…` (bench60). No road changed; SUMO refuses a
car that tries the turn. In the route table of a repeated-day run 8 of 26,352 modelled cars used it. The old maps keep their fingerprints.
Comparison 2 must use these copies, and waits for the answers on rows 2 and 4.

## Sources
[2017 left turns](https://ikon.mn/n/12qd) · [January 2023 ring](https://ikon.mn/n/2rt4) · [March 2023 U-turns](https://ikon.mn/n/2tkc) ·
[March 2023, 21-day trials](https://eguur.mn/398098/) · [May 2023 night direction](https://ikon.mn/n/2ux8) · 2024 closures
[1](https://ikon.mn/n/38tr) [2](https://ikon.mn/n/39e7) [3](https://ikon.mn/n/39ba) · traffic centre report 2022 (cdn.ubtraffic.mn)
