# Did the alternatives receive the same entering traffic?

VERIFIED SOFTWARE TEST counts, under the ASSUMED exact equality rule in README.
Each window is [0,300), [300,600), etc.; the final partial window is kept.
A smaller total is less inserted traffic; fewer in a window changes its timing.
Different entrance edge IDs are deliberately not silently combined after a redraw.
If starting-road IDs differ, physical per-entrance equality is UNKNOWN without a
position mapping; the raw-ID flag stays unequal, not a pass. Overall counts
remain directly comparable. An ID change alone does not prove less traffic.
Even equal boundary insertion is insufficient to prove equal target-crossing arrivals.
This is an exposure diagnostic, not a new acceptance test or a repair.

| Matched cases | Seeds equal in every overall window | Seeds with same starting IDs | Seeds equal by raw ID/window | Candidate minus control entrants | Windows with fewer entrants |
|---|---:|---:|---:|---:|---:|
| enebish/25: base → M2 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| enebish/25: base → M3 | 2/3 | 3/3 | 2/3 | 0.00 | 0.00–1.00 |
| enebish/25: base → old | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| enebish/25: base → red2 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| enebish/25: base → split2 | 2/3 | 3/3 | 2/3 | 0.00 | 0.00–1.00 |
| enebish/25: base → straightFirst | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| enebish/50: base → M2 | 0/3 | 3/3 | 0/3 | -479.00–175.00 | 5.00–10.00 |
| enebish/50: base → M3 | 0/3 | 3/3 | 0/3 | -88.00–1291.00 | 3.00–8.00 |
| enebish/50: base → old | 0/3 | 3/3 | 0/3 | -78.00–1168.00 | 5.00–8.00 |
| enebish/50: base → red2 | 0/3 | 3/3 | 0/3 | -127.00–1113.00 | 5.00–9.00 |
| enebish/50: base → split2 | 0/3 | 3/3 | 0/3 | -921.00–1059.00 | 4.00–12.00 |
| enebish/50: base → straightFirst | 0/3 | 3/3 | 0/3 | -1644.00–-817.00 | 9.00–14.00 |
| lane_continuity/1: before → after | 0/3 | 3/3 | 0/3 | 0.00–61.00 | 0.00–2.00 |
| lane_continuity/10: before → after | 0/3 | 3/3 | 0/3 | -5.00–10.00 | 3.00–5.00 |
| lane_continuity/11: before → after | 0/3 | 3/3 | 0/3 | -11.00–19.00 | 2.00–8.00 |
| lane_continuity/2: before → after | 0/3 | 3/3 | 0/3 | 42.00–125.00 | 5.00 |
| lane_continuity/3: before → after | 0/3 | 3/3 | 0/3 | -21.00–-14.00 | 5.00–8.00 |
| lane_continuity/4: before → after | 0/3 | 3/3 | 0/3 | -13.00–6.00 | 6.00–8.00 |
| lane_continuity/5: before → after | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| lane_continuity/6: before → after | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| lane_continuity/7: before → after | 0/3 | 3/3 | 0/3 | -1093.00–222.00 | 2.00–9.00 |
| lane_continuity/8: before → after | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| lane_continuity/9: before → after | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| lane_counts/D_s42: before → control | 0/3 | 0/3 | 0/3 | 57.00–63.00 | 6.00–7.00 |
| lane_counts/D_s42: before → flare | 0/3 | 0/3 | 0/3 | 57.00–63.00 | 4.00–9.00 |
| lane_counts/D_s42: before → two | 0/3 | 0/3 | 0/3 | 37.00–41.00 | 4.00–6.00 |
| lane_counts/N_s42: before → control | 0/3 | 0/3 | 0/3 | 124.00–126.00 | 4.00–5.00 |
| lane_counts/N_s42: before → flare | 0/3 | 0/3 | 0/3 | 99.00–101.00 | 4.00–5.00 |
| lane_counts/N_s42: before → two | 0/3 | 0/3 | 0/3 | 75.00–76.00 | 3.00–4.00 |
| mapgap/east: frozen → new | 0/3 | 3/3 | 0/3 | 0.00 | 4.00–6.00 |
| mapgap/north: frozen → new | 2/3 | 3/3 | 2/3 | 0.00 | 0.00–1.00 |
| mapgap/south: frozen → new | 1/3 | 3/3 | 1/3 | 0.00 | 0.00–1.00 |
| median/2: same → closed | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| median/2: same → joined | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| median/6: same → closed | 0/3 | 3/3 | 0/3 | 0.00–459.00 | 0.00–1.00 |
| median/6: same → joined | 1/3 | 3/3 | 1/3 | 0.00–459.00 | 0.00 |
| pilot/central_post: base → red2 | 0/3 | 3/3 | 0/3 | -117.00–-112.00 | 12.00–13.00 |
| pilot/central_post: base → smooth | 0/3 | 3/3 | 0/3 | -35.00–-31.00 | 7.00–9.00 |
| pilot/central_post: base → textbook | 0/3 | 3/3 | 0/3 | -365.00–-306.00 | 13.00–15.00 |
| pilot/ikh_mongol: base → red2 | 0/3 | 3/3 | 0/3 | -187.00–-139.00 | 11.00–14.00 |
| pilot/ikh_mongol: base → smooth | 0/3 | 3/3 | 0/3 | 19.00–101.00 | 5.00–7.00 |
| pilot/ikh_mongol: base → textbook | 0/3 | 3/3 | 0/3 | -699.00–-697.00 | 15.00 |
| repair/1: base → trial | 0/3 | 3/3 | 0/3 | -2108.00–575.00 | 4.00–10.00 |
| repair/10: base → trial | 0/3 | 3/3 | 0/3 | -720.00–1149.00 | 0.00–5.00 |
| repair/11: base → trial | 0/3 | 3/3 | 0/3 | -13.00–775.00 | 3.00–5.00 |
| repair/12: base → mapped | 0/3 | 3/3 | 0/3 | -283.00–524.00 | 4.00–10.00 |
| repair/2: base → trial | 0/3 | 3/3 | 0/3 | -1256.00–94.00 | 3.00–10.00 |
| repair/3: base → wall | 0/3 | 3/3 | 0/3 | -629.00–38.00 | 6.00–10.00 |
| repair/4: base → allow | 0/3 | 3/3 | 0/3 | -2551.00–-976.00 | 10.00–11.00 |
| repair/4: base → ban | 0/3 | 3/3 | 0/3 | -2245.00–-921.00 | 9.00–12.00 |
| repair/5: base → reverse | 0/3 | 3/3 | 0/3 | -112.00–180.00 | 4.00–8.00 |
| repair/5: base → zipper | 0/3 | 3/3 | 0/3 | -946.00–210.00 | 4.00–11.00 |
| repair/6: base → trial | 0/3 | 3/3 | 0/3 | -1351.00–188.00 | 5.00–12.00 |
| repair/7: base → early | 0/3 | 3/3 | 0/3 | -788.00–70.00 | 7.00–10.00 |
| repair/7: base → late | 0/3 | 3/3 | 0/3 | -438.00–296.00 | 6.00–7.00 |
| repair/8: base → trial | 0/3 | 3/3 | 0/3 | 1912.00–4648.00 | 0.00–3.00 |
| repair/9: base → curve | 0/3 | 3/3 | 0/3 | -24.00–190.00 | 2.00–5.00 |
| repair_shares/10_75: base → trial | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| repair_shares/11_50: base → trial | 0/3 | 3/3 | 0/3 | -10.00–69.00 | 5.00 |
| repair_shares/8_25: base → trial | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| reported_lights/D_s42: baseline → equal | 0/3 | 3/3 | 0/3 | 0.00 | 4.00 |
| reported_lights/D_s42: baseline → permissive | 2/3 | 3/3 | 2/3 | 0.00 | 0.00–1.00 |
| reported_lights/D_s42: baseline → protected | 0/3 | 3/3 | 0/3 | 0.00 | 3.00–4.00 |
| reported_lights/D_s7: baseline → equal | 0/3 | 3/3 | 0/3 | 0.00 | 5.00–7.00 |
| reported_lights/D_s7: baseline → permissive | 2/3 | 3/3 | 2/3 | 0.00 | 0.00–1.00 |
| reported_lights/D_s7: baseline → protected | 0/3 | 3/3 | 0/3 | 0.00 | 5.00–6.00 |
| reported_lights/N_s42: baseline → equal | 0/3 | 3/3 | 0/3 | -146.00–-127.00 | 9.00 |
| reported_lights/N_s42: baseline → permissive | 2/3 | 3/3 | 2/3 | 0.00 | 0.00–1.00 |
| reported_lights/N_s42: baseline → protected | 0/3 | 3/3 | 0/3 | -160.00–-140.00 | 9.00 |
| reported_lights/N_s7: baseline → equal | 0/3 | 3/3 | 0/3 | -161.00–-155.00 | 9.00 |
| reported_lights/N_s7: baseline → permissive | 2/3 | 3/3 | 2/3 | 0.00 | 0.00–1.00 |
| reported_lights/N_s7: baseline → protected | 0/3 | 3/3 | 0/3 | -209.00–-190.00 | 9.00–10.00 |
| split_road/120: cuts0_side0 → cuts1_side0 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/120: cuts0_side0 → cuts1_side1 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/120: cuts0_side0 → cuts4_side0 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/120: cuts0_side0 → cuts4_side1 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/120: cuts0_side0 → cuts9_side0 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/120: cuts0_side0 → cuts9_side1 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/200: cuts0_side0 → cuts1_side0 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/200: cuts0_side0 → cuts1_side1 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/200: cuts0_side0 → cuts4_side0 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/200: cuts0_side0 → cuts4_side1 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/200: cuts0_side0 → cuts9_side0 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| split_road/200: cuts0_side0 → cuts9_side1 | 3/3 | 3/3 | 3/3 | 0.00 | 0.00 |
| variants/25: M1 → M2 | 1/3 | 3/3 | 1/3 | 0.00 | 0.00–2.00 |
| variants/25: M1 → M3 | 0/3 | 3/3 | 0/3 | 0.00 | 1.00 |
| variants/50: M1 → M2 | 0/3 | 3/3 | 0/3 | -144.00–337.00 | 6.00–8.00 |
| variants/50: M1 → M3 | 0/3 | 3/3 | 0/3 | -62.00–322.00 | 5.00–7.00 |
| variants/place: permissive → prohibited | 0/3 | 3/3 | 0/3 | 218.00–223.00 | 4.00–7.00 |
| variants/place: permissive → protected | 0/3 | 3/3 | 0/3 | -155.00–-144.00 | 10.00–11.00 |
