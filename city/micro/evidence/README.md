# What public sources say about the problem junctions

Searched on 2026-12-31. Nobody visited or filmed anything. Every fact, with its link, date and how much
to trust it, is in `junction_facts.csv`. No vehicle counts were copied, and no sealed files were opened.

This is about the **inputs** of the model only. It does not test the model and says nothing about its
accuracy (the exam result is in `city/results/exam.txt`).

## Words used

| status | meaning |
|---|---|
| VERIFIED | the operator's or city's own report says it, and nothing newer found disagrees |
| MAPPED | drawn or tagged in OpenStreetMap, a free map edited by volunteers |
| REPORTED | news, an announcement, or an older study says it |
| CONFLICTING | sources disagree |
| UNKNOWN | no source found: do not guess, test more than one choice |

A **phase** is one step of a traffic light (the group of movements that are green together). **All-red** is
a short pause when every direction is red. A **scenario** is one "what if" version of the model.

## Place 1 (Нарны гүүр / Дунд голын гудамж)

**The southbound left turn is allowed, as far as public sources show. Confidence: medium.**

- 2019-10: a left-turn ban here, but for cars coming from the **south**. Not our movement.
- 2023-03: a trial about the left **U-turn** (turning back). The traffic centre's report says both that the
  route was changed and that the old way came back from 2023-03-29.
- 2024-12-30: announced that from 2025-01-06 the left turn and U-turn from the north would be banned, and
  parts of Дунд голын гудамж made one-way.
- 2025-01-06: **postponed with no new date**. Traffic continued as before.
- 2025-10: the city widened the U-turn road under the bridge, saying many cars still U-turn at this junction.
- 2026-09 to 2026-12: a second U-turn road under the bridge opened (west side), the road was resurfaced, and a
  two-level junction is planned for 2027. No ban was found in any of this.

So the model should **keep** the left turn (and the U-turn). The queue there is not explained by a ban. It is
still unknown whether there is a left arrow and how long it is green. A "banned, cars take another route"
scenario is still worth running, because a missing announcement is not proof.

## Other places, short version

| place | what is known | what stays unknown |
|---|---|---|
| Энэбиш x Эх нялхас | light; left arrow **before** straight green (2023); right turn on red since 2025-09 | green and red times |
| Тасганы овоо (taken to be Энэбиш x Хувьсгалын зам; the match is our inference) | light; right turn on red since 2025-09 | left arrow, phases |
| Merge before Баянбүрд | 3 lanes must go into 2 (map) | who gives way |
| Баянбүрд roundabout | it has a light programme; rebuild only planned | which approaches are lit |
| Баянхошуу x Толгойт | lanes (map) | light or not; effect of road works |
| Алтай-3 | nothing beyond the map | light or not |
| Peace Ave x Олимпийн | **no left turn** from Peace Avenue (map; one older news item) | U-turn |
| Central Post | **no left turn from the west** (map) | - |
| 120 мянгатын | light | green times |
| Сансарын тойрог merge | 5 lanes into 3 (map) | who gives way |

## What to change in the simulation (suggestions, nothing was changed)

1. Place 1: keep the southbound left turn. Test: protected arrow, turn that gives way to oncoming cars,
   one or two left lanes, and the ban with rerouting.
2. Энэбиш x Эх нялхас: give the east and west approaches a left arrow as the first phase.
3. Central Post: remove the left turn from the west and send those cars another way.
4. Right turn on red (giving way) at Тасганы овоо and Эх нялхас.
5. Check the network has the new Толгойт to Ард Аюуш road (opened 2025-10-31).
6. Where a fact is UNKNOWN, run the same trips under each choice and report which results change.
   Never pick a choice because traffic flows better with it.

The all-red value of 0 seconds comes from a JICA (Japan's aid agency) study from 2022. It is old, so label it
ASSUMED and also try 2 seconds (ASSUMED).

## What could not be checked

- Street-level pictures: Mapillary is blocked by the search tool, and KartaView failed a security
  (certificate) check. Neither was bypassed.
- Videos: no useful driving video was found, and video pictures cannot be viewed from here.
- Satellite pictures: not examined.
- Facebook: only short search previews were seen (pages need a login).
- The traffic police site opens, but no newer turn-ban list was found there.

So no sign or road marking was actually seen anywhere in this research.
