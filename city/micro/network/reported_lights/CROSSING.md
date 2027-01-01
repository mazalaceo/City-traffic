# Хайлааст candidate crossing

REPORTED light: TCC 2023 page 34 and the September 2025 right-turn release,
as transcribed in `../../evidence/junction_facts.csv`. The location match is
only **likely**. MAPPED centre in v25p: 47.9492158 N, 106.9139827 E.
Its unnamed side road is OSM way 198680844. Following that way towards a
Хайлааст-named filling station suggests the match; it does not prove it.

VERIFIED (v25p): one joined junction already covers both carriageways and
all 17 turns. One new controller serves every external incoming movement.
No internal connection gets another signal, and no lane or turn is removed.
There is no connector between separately timed parts. Queues can still block
an exit or wait inside this single junction; measured internal long stops
are reported separately. An isolated-movement pass is not a demand safety pass.

MAPPED road directions; lane counts are VERIFIED generated-map values:

| Approach | Existing incoming edge | Lanes | Movement numbers |
|---|---|---:|---|
| North, Чингэлтэйн өргөн чөлөө | `443496061#4~16` | 2 | 0–4 |
| East, unnamed side road | `198680844#1~6` | 2 | 5–8 |
| South, Чингэлтэйн өргөн чөлөө | `1010694249~13` | 4 | 9–12 |
| West, unnamed side road | `-198680844#5~4` | 2 | 13–16 |

VERIFIED numbering from original request-table order:

| Numbers | Movement |
|---|---|
| 0 / 1–3 / 4 | North right / straight / left |
| 5 / 6–7 / 8 | East right / straight / left |
| 9 / 10–11 / 12 | South right / straight / left |
| 13 / 14–15 / 16 | West right / straight / left |

The reported “right turn on the west side” may mean another stop line.
ASSUMED option: movement 13, from the west approach towards the south, keeps
yielding green throughout. Movement 0, from north towards west, is a different
possible interpretation to ask about. The 2023 wording describes a proposal;
the 2025 report names no approach. No actual western stop line is verified.

All programme values below are **ASSUMED**, fixed without looking at delay:

| Programme | Green stages, in order | Green per stage |
|---|---|---:|
| permissive | North+south, then east+west; lefts give way | 35 s |
| protected | Main straight/right, main left, side straight/right, side left | 12.5 s |
| equal (corrected) | North alone, east alone, south alone, west alone | 12 s |

Each green is followed by 4 s yellow. Clearing is 6 s for permissive/protected
and 6.5 s nominal for corrected equal. The programmed phase durations sum to
90 s. The original 12.5 s equal greens were found to execute as 12/13 s at the
source one-second step; that version failed equality and is retained separately.
The correction allocates the remaining half-second per stage to clearing.
`evidence/clock_checks.json` records realised timings; no delay chose this fix.
The neighbouring map controllers have nominal 90 s cycles; their actual
actuated cycle lengths and all real city timings are UNKNOWN.
`evidence/neighbours.json` records the supplied nominal programmes.

VERIFIED calculation from existing internal paths: the longest moving-car
clearance estimate is about 4.188 s, including an ASSUMED 5 m vehicle at the
slowest speed limit along its path. Ceil to 5 s, plus an ASSUMED 1 s margin,
gives a 6 s minimum. Vehicles may travel more slowly or stop: this calculation is not a
physical guarantee. Existing conflicts and yielding responses are preserved;
conflicting priority greens are rejected before any demand run.

Every simulation result is a SOFTWARE TEST. No simulation here has passed an exam.
