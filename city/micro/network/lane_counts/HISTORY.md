# Rounds 1–5: SOFTWARE TEST history, not traffic measurements

VERIFIED accepted inventory: 984 wide road segments, 87 possible shortages.
The original long list had 296 local questions; the accepted physical shortlist
has at most 12 streets and 1 m / 2 m distance sensitivity. Lane jumps are separate.
REPORTED city page, 29 August 2024: one kilometre, 14–16 m, four lanes total.
VERIFIED requester confirmation of that quotation. Current street conditions UNKNOWN.
Ногоон нуурын гудамж has no correction source; lane count remains unchanged.

Round 1: two/flare drawings had 33/39 endpoint gaps, maximum 36.325 m.
Thirty replay records were INVALID. Request dimensions did not prove continuity.
Review corrected reference/centre-line mixing, provenance and directional tags.
Invalid detailed runs and duplicate reports were removed; these are their aggregates.

Round 2: copied old curves closed the gaps. Thirty new runs found collision totals
before=3, two=132, flare=122. Both drawings REJECTED, irrespective of delay.
New shared receiving lanes lacked yield rules. A separate middle-crossing error
split a left-turn path halfway and moved its waiting point onto opposing traffic.

Round 3: ASSUMED class/right-hand merge rules and old-parameter waiting positions.
Eight paired tiny proofs passed: loser delayed 3 s, winner 0 s, no collision.
Fifty saved runs include ten additional original-map seeds per demand.
Original-map largest per-run collision counts: D=2, N=5. Whole joining junctions
must have zero collision. Residual northern events violated that gate for both
versions; both REJECTED. Exact intended receiving-stream pairs had zero events.

Round 4: rigid ASSUMED 5 m x 1.8 m waiting car, all interacting pairs checked.
Two: 280 ordered pairs, 79 regressions, 3 partial moves, 12 blocked waiting links.
Flare: 278 pairs, 70 regressions, 3 partial moves, 9 blocked links.
Some required waits lie before kept road ends; another needs new waiting topology.
No round-4 vehicle runs; both REJECTED. This failed the fixed-road-end method,
not the four-total-lane source or every possible junction redesign.

Round 5: full-area redraw control, unchanged lane counts. Existing shape points
>=30 m from both ends caused expansion; checking stored lane ends enlarged it
further to 6,044 junctions, 15,572 roads, 1,542 cuts. A slow static check was
interrupted, then the stricter-boundary control rebuilt; no vehicle runs occurred.
Control retained 33,055 lane links and lights, loaded without new warnings, and
passed independent outside byte proof (187,586,734 bytes). It failed 374 yielding
relations, 1,456 times beyond 2%, and 955 cut seams (maximum 4.3722 m).
Both lane-change drawings NOT BUILT. The control was rejected before traffic.
The requester identified the cutting rule as the expansion cause, not evidence
against complete redraw. Forty-three unit/regression tests passed.
Round-5 free-time table retains all failures; passing rows are summarized above.
Programs/tests for rounds 1–5 are in old_method/; retained evidence is compressed.

The 21-node corridor list was accepted after the 15-node work cap stopped round 6.
The approved continuation retained 50 INVALID N records: the first numeric split
used a half-length threshold; its first fix accidentally reused the direction flag
as an edge name. Both defects are covered by a failing-then-passing route test.
Corrected position audits/replays supersede those records. Early tiny fixtures
allowed lane choices; valid probes use the earlier last-metre-at-rest protocol.
