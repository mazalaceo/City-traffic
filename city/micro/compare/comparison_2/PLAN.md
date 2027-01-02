# Comparison 2: map v25z against the reference. Plan written 2 January 2027, before any run of it

SOFTWARE TEST. No car-by-car simulation has passed an exam.

**Question.** May the corrections below join the working map together, without carrying the same cars clearly worse than the reference map (bench60)?

**The new map v25z = v25p (accepted in comparison 1) plus:**
| Correction | Evidence | Certainty |
|---|---|---|
| Crossings 8 and 10 drawn again (v25x) | cars overlapped there on the old drawing (`../../network/junction_repair/RESULTS_v25p.md`) | PROVISIONAL |
| Light at R16, left turns give way | the city reports a light there; timing ASSUMED | PROVISIONAL |
| Light at R43 (Хайлааст), no lane changes inside the crossing | HIGHLY PROBABLE that it exists; timing ASSUMED. Joins ONLY if round 4 says yes (`../../network/add_lights/PLAN4.md`) | PROVISIONAL |
| The loop through both slip roads at Төв шуудан is closed | LOCAL KNOWLEDGE: impossible and illegal (`../../network/close_turn/`) | one person, no photo |

None was chosen because traffic flows better: each was fixed before its effect on city traffic was known. Not in it: the published light plan of 2022 at Төв шуудан
and the missing left-turn ban there. They change the same light and get their own comparison, because nobody knows whether the 2022 plan still runs.

**Method.** `../METHOD_1.md`, unchanged: 20 learning sequences (random numbers 101 to 120), 12 mornings each, last 3 measured, limit 1.25, judged ONCE after all have finished.
The 20 sequences on the reference map are taken over unchanged from comparison 1; only the new map is driven. Number of maps tried: 2. The tool writes this
number down but does not judge more strictly because of it, so every further map tried adds a little chance of a lucky ACCEPTED. Always report the number.

**What each answer leads to, fixed now.**
- ACCEPTED: v25z becomes the working map for main-road trip ends and 30 % of the cars. All provisional labels stay until full traffic is tested.
- FAILED: v25p stays. Each correction is then tested alone.
- INCONCLUSIVE: v25p stays the working map, v25z stays experimental. No extra sequences are added to this comparison.

**Also reported, never judged:** the same table for v25z against v25p. These use the same random numbers, but the limit and the method were not made for this pair.

**Limits.** 30 % of the cars, 90 minutes, main-road trip ends. An answer says nothing about single corrections, and nothing about real traffic.
