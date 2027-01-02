# Comparison 1: corrected map against reference map. Verdict: ACCEPTED

2 January 2027, 11:06 UTC. Judged once, with the method frozen before any run (`../METHOD_1.md`).
**SOFTWARE TEST.** No car-by-car simulation has passed an exam. The only exams passed are those of the older city
model, which has no single cars (`city/results/exam.txt`: driving times, median error 11 %, 10 of 10 routes in range;
junctions, median error 11 %, 5 of 6 within the limit).

**Question.** Does the corrected map (v25p, "D") carry the same cars clearly worse than the reference map (bench60, "F")?
**Setup.** 20 separately learned sequences on each map, 12 mornings each, 480 simulated mornings. The last 3 mornings of
each sequence are measured. Each morning has the same 26,352 cars on both maps: 30 % of the modelled trips, 90 minutes.

| Per morning, average | Reference | Corrected | Ratio corrected / reference (90 % range) | Limit 1.25 |
|---|---|---|---|---|
| Delay per scheduled car, seconds (MAIN) | 163-169 | 131-135 | 0.77-0.83 (0.75-0.86) | met |
| Cars moved on after standing 300 s, events | 61 | 47 | 0.76 (0.50-1.12) | met |
| Cars that did not finish | 51 | 23 | 0.45 (0.22-0.85) | met |
| Cars that stood 300 s anywhere | 13.3 | 9.1 | not judged, diagnostic only | |
| Distance per car, m (lower bound) | 7,633 | 7,491 | not judged | |

Delay has two values per map because cars that did not finish or were moved on have an unknown true delay. Every car
counts, also those. In all 20 pairs the corrected map's highest delay is below the reference's lowest. For cars moved
on, 7 of 20 pairs went the other way, so that difference may be chance.

**Checked a second time** with a separate short calculation (20,000 draws of whole sequences): the same ratios, and
a 90 % range of 0.81-0.85 for the least favourable reading.

## What this means
- The corrections did not make traffic in the computer worse. By the written rule, v25p replaces bench60 as the
  reference for further map work WITH MAIN-ROAD TRIP ENDS AND 30 % OF THE CARS. Full traffic is a separate test.

## What it does not mean
- **Not "20 % less traffic jam in Ulaanbaatar".** Nothing was built in the city. Two drawings of the same streets differ.
- **Not "the corrected map is closer to reality".** Less delay is not evidence of being right. The corrections were
  accepted one by one because of evidence about the streets. The size of this gap shows how much drawing errors matter.
- Nothing about building trip ends (v25p "N"), other hours, or single junctions.
- WHY the delay is lower was not studied. Many things changed together; the shorter distance is one visible difference.

Files: `result.json.gz` (every sequence and morning; SHA-256 of the unpacked file
`4077311f1ea77b7ef69940c02d29cdab943a8007aed2227fda98a2997c23e216`), `lock.json` (settings and fingerprints fixed before the start).
