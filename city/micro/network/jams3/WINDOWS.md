# Recorded windows

VERIFIED SOFTWARE TEST observations from validated unchanged-map prefixes.
Each place has three bad and three zero-lift source mornings. Good means zero
lifts over the full supplied morning, not zero delay in this short recording.
Continuous stops of 20 s are recorded; 100 s is an ASSUMED extra summary filter.
An onset marked censored was already in progress when recording began.
Dependency arrows are candidates from SUMO queries (ASSUMED interpretation),
not a claim that every conflicting car actually prevents motion.
Times can differ from stop onset by one simulation step (1 s).

## chingelt

| Role / morning | Window, s | First lift in named group | First 100 s stop: car / onset | Max cars waiting 20 s |
|---|---|---|---|---:|
| bad N_s7/chance1000_16 | 494.0–934.0 | v23362 / 914.0 / yield | v23362 / 614 | 14 |
| bad N_s7/chance1000_18 | 519.0–959.0 | v53224 / 939.0 / yield | v53224 / 639 | 17 |
| bad N_s7/chance2000_19 | 515.0–955.0 | v53224 / 935.0 / yield | v53224 / 635 | 22 |
| good D_s42/chance1000_18 | 494.0–934.0 | none | v82552 / 527 | 20 |
| good D_s42/chance1000_19 | 515.0–955.0 | none | v27848 / 770 | 10 |
| good D_s42/chance2000_16 | 519.0–959.0 | none | v2776 / 651 | 19 |

### bad N_s7/chance1000_16

Paired with N_s7/chance1000_16. Full route demand matches: bad reference.
Replay validation: 3 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v79416, onset 538, lane -198680844#5~4_1, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -198680844#5~4 → -198680844#1: 18
- -198680844#5~4 → -443496061#5: 4
- -198680844#5~4 → 1428339672#1: 20
- 1010694249~13 → -198680844#1: 10
- 1010694249~13 → -443496061#5: 39
- 1010694249~13 → 198680844#4: 10
- 198680844#1~6 → 1428339672#1: 3
- 198680844#1~6 → 198680844#4: 7
- 443496061#4~16 → -198680844#1: 1
- 443496061#4~16 → 1428339672#1: 82
- 443496061#4~16 → 198680844#4: 8

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{"(False, False, True, 'm')": 63}`

At 558 s (first persistent stop):

- v79416: -198680844#5~4_1, position 58.03 m, wait 20 s; near leader → v5434; next light [['cluster_13824095129_2083723234', 0, 2237.28106718, 'G']].
- v5434: :cluster_13131463703_13830563348_2083723203_2083723205_#1more_10_1, position 16.86 m, wait 0 s; no candidate from these queries; next light [].

At 634 s:

- v23362: 198680844#1~6_1, position 265.65 m, wait 20 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 27, 1066.98101583, 'r']].

At 637 s:

- v40379: 198680844#1~6_1, position 258.15 m, wait 20 s; near leader → v23362; next light [].
- v23362: 198680844#1~6_1, position 265.65 m, wait 23 s; no candidate from these queries; next light [].

At 665 s:

- v23362: 198680844#1~6_1, position 265.65 m, wait 51 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 27, 1066.98101583, 'r']].

At 715 s:

- v23362: 198680844#1~6_1, position 265.65 m, wait 101 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 27, 1066.98101583, 'y']].

At 815 s:

- v23362: 198680844#1~6_1, position 265.65 m, wait 201 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 27, 1066.98101583, 'G']].

At 910 s:

- v23362: 198680844#1~6_1, position 265.65 m, wait 296 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 27, 1066.98101583, 'r']].


### bad N_s7/chance1000_18

Paired with N_s7/chance1000_18. Full route demand matches: bad reference.
Replay validation: 2 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v68085, onset 534, lane -198680844#5~4_0, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -198680844#5~4 → -198680844#1: 15
- -198680844#5~4 → -443496061#5: 3
- -198680844#5~4 → 1428339672#1: 15
- 1010694249~13 → -198680844#1: 10
- 1010694249~13 → -443496061#5: 47
- 1010694249~13 → 198680844#4: 10
- 198680844#1~6 → 1428339672#1: 3
- 198680844#1~6 → 198680844#4: 7
- 443496061#4~16 → -198680844#1: 1
- 443496061#4~16 → 1428339672#1: 75
- 443496061#4~16 → 198680844#4: 9

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{"(False, False, True, 'm')": 59}`

At 554 s (first persistent stop):

- v68085: -198680844#5~4_0, position 58.03 m, wait 20 s; no candidate from these queries; next light [].

At 659 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 20 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34100569, 'r']].

At 672 s:

- v64736: -198680844#5~4_0, position 58.03 m, wait 20 s; no candidate from these queries; next light [['joinedS_cluster_14075209120_6236433290_6236433296_cluster_1712421366_5472989220', 28, 3779.51109224, 'y']].

At 690 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 51 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34100569, 'G']].

At 740 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 101 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34100569, 'r']].

At 840 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 201 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34100569, 'r']].

At 935 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 296 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34100569, 'r']].


### bad N_s7/chance2000_19

Paired with N_s7/chance2000_19. Full route demand matches: bad reference.
Replay validation: 5 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v74182, onset 523, lane -198680844#5~4_1, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -198680844#5~4 → -198680844#1: 9
- -198680844#5~4 → -443496061#5: 3
- -198680844#5~4 → 1428339672#1: 12
- 1010694249~13 → -198680844#1: 13
- 1010694249~13 → -443496061#5: 50
- 1010694249~13 → 198680844#4: 10
- 198680844#1~6 → 1428339672#1: 7
- 198680844#1~6 → 198680844#4: 3
- 443496061#4~16 → -198680844#1: 1
- 443496061#4~16 → 1428339672#1: 79
- 443496061#4~16 → 198680844#4: 11

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{"(False, False, True, 'm')": 58}`

At 543 s (first persistent stop):

- v74182: -198680844#5~4_1, position 58.03 m, wait 20 s; no candidate from these queries; next light [].

At 655 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 20 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34105761, 'r']].

At 685 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 50 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34105761, 'G']].

At 735 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 100 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34105761, 'r']].

At 835 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 200 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34105761, 'y']].

At 930 s:

- v53224: 198680844#1~6_1, position 265.65 m, wait 295 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34105761, 'r']].


### good D_s42/chance1000_18

Paired with N_s7/chance1000_16. Full route demand matches: False.
Replay validation: 1 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v68760, onset 522, lane -198680844#5~4_0, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -198680844#5~4 → -198680844#1: 17
- -198680844#5~4 → -443496061#5: 6
- -198680844#5~4 → 1428339672#1: 22
- 1010694249~13 → -198680844#1: 8
- 1010694249~13 → -443496061#5: 41
- 1010694249~13 → 198680844#4: 20
- 198680844#1~6 → 1428339672#1: 3
- 198680844#1~6 → 198680844#4: 9
- 443496061#4~16 → 1428339672#1: 61
- 443496061#4~16 → 198680844#4: 6

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 542 s (first persistent stop):

- v68760: -198680844#5~4_0, position 58.03 m, wait 20 s; no candidate from these queries; next light [].


### good D_s42/chance1000_19

Paired with N_s7/chance2000_19. Full route demand matches: False.
Replay validation: 1 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v66307, onset 632, lane -198680844#5~4_0, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -198680844#5~4 → -198680844#1: 21
- -198680844#5~4 → -443496061#5: 8
- -198680844#5~4 → 1428339672#1: 26
- 1010694249~13 → -198680844#1: 6
- 1010694249~13 → -443496061#5: 30
- 1010694249~13 → 198680844#4: 18
- 198680844#1~6 → 1428339672#1: 8
- 198680844#1~6 → 198680844#4: 13
- 443496061#4~16 → 1428339672#1: 63
- 443496061#4~16 → 198680844#4: 7

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 652 s (first persistent stop):

- v66307: -198680844#5~4_0, position 58.03 m, wait 20 s; no candidate from these queries; next light [].


### good D_s42/chance2000_16

Paired with N_s7/chance1000_18. Full route demand matches: False.
Replay validation: 1 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v33616, onset 498, lane 198680844#1~6_1, censored = True.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -198680844#5~4 → -198680844#1: 22
- -198680844#5~4 → -443496061#5: 7
- -198680844#5~4 → 1428339672#1: 29
- 1010694249~13 → -198680844#1: 8
- 1010694249~13 → -443496061#5: 31
- 1010694249~13 → 198680844#4: 17
- 198680844#1~6 → 1428339672#1: 12
- 198680844#1~6 → 198680844#4: 13
- 443496061#4~16 → 1428339672#1: 63
- 443496061#4~16 → 198680844#4: 8

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 520 s (first persistent stop):

- v33616: 198680844#1~6_1, position 265.65 m, wait 22 s; no candidate from these queries; next light [['joinedS_13131426196_6236502691_6236574719_cluster_13131426197_14108944894_14108944895_14108971943_#5more', 6, 1072.34100596, 'r']].

## sambuu

| Role / morning | Window, s | First lift in named group | First 100 s stop: car / onset | Max cars waiting 20 s |
|---|---|---|---|---:|
| bad N_s7/chance1000_17 | 545.0–985.0 | v51592 / 965.0 / yield | v51592 / 665 | 53 |
| bad N_s7/chance1000_20 | 623.0–1063.0 | v47110 / 1043.0 / jam | v47110 / 743 | 36 |
| bad N_s7/chance2000_19 | 570.0–1010.0 | v36173 / 990.0 / jam | v65071 / 574 | 47 |
| good N_s7/chance1000_16 | 623.0–1063.0 | none | none | 12 |
| good N_s7/chance2000_17 | 545.0–985.0 | none | none | 16 |
| good N_s7/day_019 | 570.0–1010.0 | none | none | 8 |

### bad N_s7/chance1000_17

Paired with N_s7/chance1000_17. Full route demand matches: bad reference.
Replay validation: 4 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v61751, onset 526, lane 356298476#1_0, censored = True.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -356298468 → -356298472: 5
- 1553860617 → -356298468: 6
- 356298468 → 134370583: 7
- 356298468 → 356298474: 10
- 356298472 → 356298468: 20
- 356298476#1 → 81528745#0: 26
- 81528773#4 → -356298468: 2
- 81528773#4 → 134370583: 9

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{"(True, True, True, 'G')": 32, "(False, True, True, 'y')": 4, "(False, False, True, 'r')": 78}`

At 546 s (first persistent stop):

- v61751: 356298476#1_0, position 22.60 m, wait 20 s; no candidate from these queries; next light [['joinedS_1653176512_200778676', 14, 1.00101211607, 'r']].

At 685 s:

- v51592: -356298468_1, position 0.06 m, wait 20 s; reverse query: this car yields to neighbour → v3284; next light [['joinedS_1653176512_200778676', 10, 0.141814560842, 'G']].
- v3284: :200778676_8_0, position 10.49 m, wait 44 s; near leader → v45757; stationary crossing occupant → v41224; next light [['joinedS_1653176512_200778676', 7, 9.42524373395, 'G']].
- v45757: :200778676_3_1, position 20.36 m, wait 50 s; stationary response foe → v3284; next light [['joinedS_1653176512_200778676', 8, 1.00101225123, 'r']].
- v41224: :1653176512_5_0, position 24.60 m, wait 17 s; no candidate from these queries; next light [].

At 686 s:

- v72932: 81528773#4_1, position 21.74 m, wait 20 s; no candidate from these queries; next light [['joinedS_1653176512_200778676', 4, 1.00102870272, 'r']].

At 715 s:

- v51592: -356298468_1, position 0.06 m, wait 50 s; no candidate from these queries; next light [['joinedS_1653176512_200778676', 10, 0.141814560842, 'y']].

At 765 s:

- v51592: -356298468_1, position 0.06 m, wait 100 s; stationary response foe → v61175; stationary response foe → v21675; next light [['joinedS_1653176512_200778676', 10, 0.141814560842, 'r']].
- v61175: 356298472_1, position 5.05 m, wait 1 s; no candidate from these queries; next light [].
- v21675: :200778676_3_1, position 9.14 m, wait 15 s; no candidate from these queries; next light [].

At 865 s:

- v51592: -356298468_1, position 0.06 m, wait 200 s; stationary response foe → v31949; stationary response foe → v21675; reverse query: this car yields to neighbour → v3284; reverse query: this car yields to neighbour → v66860; next light [['joinedS_1653176512_200778676', 10, 0.141814560842, 'G']].
- v31949: :200778676_3_0, position 14.61 m, wait 99 s; near leader → v84464; stationary response foe → v67562; stationary response foe → v43437; stationary response foe → v19119; next light [['joinedS_1653176512_200778676', 6, 6.74733777677, 'G']].
- v21675: :200778676_3_1, position 9.14 m, wait 115 s; near leader → v69364; stationary response foe → v67562; stationary response foe → v43437; stationary response foe → v19119; next light [['joinedS_1653176512_200778676', 8, 12.22249941, 'r']].
- v3284: :200778676_8_0, position 14.28 m, wait 132 s; near leader → v69364; stationary response foe → v26532; stationary response foe → v47110; stationary response foe → v72932; next light [['joinedS_1653176512_200778676', 7, 5.64462512932, 'G']].
- v66860: :200778676_5_2, position 7.59 m, wait 81 s; stationary crossing occupant → v31949; next light [['6236425319', 10, 791.468762265, 'r']].
- v84464: :1653176512_6_0, position 0.75 m, wait 138 s; near leader → v9233; stationary response foe → v26532; stationary response foe → v47110; stationary response foe → v32803; next light [['cluster_13824095129_2083723234', 4, 7026.97626934, 'G']].
- v67562: :200778676_5_0, position 1.39 m, wait 88 s; no candidate from these queries; next light [['6236425319', 10, 797.669316327, 'r']].
- v43437: :200778676_5_1, position 0.55 m, wait 69 s; near leader → v19119; next light [].

At 960 s:

- v51592: -356298468_1, position 0.06 m, wait 295 s; stationary response foe → v31949; stationary response foe → v21675; next light [['joinedS_1653176512_200778676', 10, 0.141814560842, 'r']].
- v31949: :200778676_3_0, position 14.61 m, wait 194 s; near leader → v84464; stationary response foe → v5246; stationary response foe → v25824; stationary response foe → v18643; next light [['joinedS_1653176512_200778676', 6, 6.74733777677, 'r']].
- v21675: :200778676_3_1, position 9.14 m, wait 210 s; near leader → v69364; stationary response foe → v5246; stationary response foe → v25824; stationary response foe → v18643; next light [['joinedS_1653176512_200778676', 8, 12.22249941, 'r']].
- v84464: :1653176512_6_0, position 0.75 m, wait 233 s; near leader → v9233; stationary response foe → v59355; stationary response foe → v22630; stationary response foe → v26532; next light [['cluster_13824095129_2083723234', 4, 7026.97626934, 'y']].
- v5246: 356298476#1_0, position 10.19 m, wait 181 s; near leader → v24606; next light [['joinedS_1653176512_200778676', 14, 13.4056316355, 'G']].
- v25824: :3617523261_1_0, position 1.44 m, wait 168 s; near leader → v18643; next light [['joinedS_1653176512_200778676', 14, 28.4144197955, 'G']].
- v18643: 356298476#1_0, position 2.69 m, wait 178 s; near leader → v5246; next light [['joinedS_1653176512_200778676', 14, 20.910139389, 'G']].
- v24606: 356298476#1_0, position 17.70 m, wait 182 s; near leader → v67562; next light [['joinedS_1653176512_200778676', 14, 5.90298613654, 'G']].


### bad N_s7/chance1000_20

Paired with N_s7/chance1000_20. Full route demand matches: bad reference.
Replay validation: 4 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v45757, onset 612, lane :200778676_3_1, censored = True.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -356298468 → -356298472: 33
- 1553860617 → -356298468: 33
- 1553860617 → 134370583: 4
- 356298468 → 134370583: 4
- 356298468 → 356298474: 8
- 356298472 → 356298468: 14
- 356298476#1 → 356298468: 1
- 356298476#1 → 81528745#0: 47
- 81528773#4 → 134370583: 4

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{"(False, False, True, 'r')": 16}`

At 632 s (first persistent stop):

- v45757: :200778676_3_1, position 20.36 m, wait 20 s; stationary response foe → v3284; next light [['joinedS_1653176512_200778676', 8, 1.00100154629, 'r']].
- v3284: :200778676_8_0, position 10.49 m, wait 15 s; no candidate from these queries; next light [].

At 763 s:

- v47110: :1653176512_3_0, position 15.01 m, wait 20 s; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 537.476026063, 'y']].
- v64424: :1653176512_1_1, position 23.26 m, wait 54 s; reverse query: this car yields to neighbour → v47110; next light [].

At 765 s:

- v54707: :1653176512_3_0, position 7.51 m, wait 20 s; near leader → v47110; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 544.97707105, 'r']].
- v47110: :1653176512_3_0, position 15.01 m, wait 22 s; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 537.476026063, 'r']].
- v64424: :1653176512_1_1, position 23.26 m, wait 56 s; near leader → v51592; stationary response foe → v7638; stationary response foe → v54707; stationary response foe → v47110; next light [['joinedS_1653176512_200778676', 10, 8.50205567893, 'r']].
- v51592: :1653176512_1_1, position 30.76 m, wait 58 s; near leader → v85334; stationary response foe → v7638; stationary response foe → v54707; stationary response foe → v47110; next light [['joinedS_1653176512_200778676', 10, 1.00103023229, 'r']].
- v7638: :1653176512_3_0, position 0.01 m, wait 18 s; no candidate from these queries; next light [].
- v81631: :1653176512_3_1, position 5.15 m, wait 14 s; no candidate from these queries; next light [].
- v64400: :1653176512_3_1, position 20.15 m, wait 19 s; no candidate from these queries; next light [].
- v19581: :1653176512_3_1, position 12.65 m, wait 15 s; no candidate from these queries; next light [].

At 795 s:

- v47110: :1653176512_3_0, position 15.01 m, wait 52 s; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 537.476026063, 'G']].
- v64424: :1653176512_1_1, position 24.14 m, wait 25 s; near leader → v51592; stationary response foe → v7638; stationary response foe → v54707; stationary response foe → v47110; next light [['joinedS_1653176512_200778676', 10, 7.61678435717, 'G']].
- v51592: -356298468_1, position 0.08 m, wait 27 s; no candidate from these queries; next light [['joinedS_1653176512_200778676', 10, 0.115705103847, 'G']].
- v7638: :1653176512_3_0, position 0.01 m, wait 48 s; near leader → v54707; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 552.478146985, 'G']].
- v54707: :1653176512_3_0, position 7.51 m, wait 50 s; near leader → v47110; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 544.97707105, 'G']].
- v81631: :1653176512_3_1, position 5.15 m, wait 44 s; near leader → v19581; next light [['GS_cluster_4265853627_4265853628', 7, 547.341402439, 'G']].
- v64400: :1653176512_3_1, position 20.15 m, wait 49 s; no candidate from these queries; next light [['GS_cluster_4265853627_4265853628', 7, 532.339313856, 'G']].
- v19581: :1653176512_3_1, position 12.65 m, wait 45 s; near leader → v64400; next light [['GS_cluster_4265853627_4265853628', 7, 539.840314479, 'G']].

At 845 s:

- v47110: :1653176512_3_0, position 15.01 m, wait 102 s; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 537.476026063, 'G']].
- v64424: :1653176512_1_1, position 24.14 m, wait 75 s; near leader → v51592; stationary response foe → v7638; stationary response foe → v54707; stationary response foe → v47110; next light [['joinedS_1653176512_200778676', 10, 7.61678435717, 'r']].
- v51592: -356298468_1, position 0.08 m, wait 77 s; stationary response foe → v8386; stationary response foe → v21675; next light [['joinedS_1653176512_200778676', 10, 0.115705103847, 'r']].
- v7638: :1653176512_3_0, position 0.01 m, wait 98 s; near leader → v54707; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 552.478146985, 'G']].
- v54707: :1653176512_3_0, position 7.51 m, wait 100 s; near leader → v47110; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 544.97707105, 'G']].
- v81631: :1653176512_3_1, position 5.15 m, wait 94 s; near leader → v19581; next light [['GS_cluster_4265853627_4265853628', 7, 547.341402439, 'G']].
- v64400: :1653176512_3_1, position 20.15 m, wait 99 s; no candidate from these queries; next light [['GS_cluster_4265853627_4265853628', 7, 532.339313856, 'G']].
- v19581: :1653176512_3_1, position 12.65 m, wait 95 s; near leader → v64400; next light [['GS_cluster_4265853627_4265853628', 7, 539.840314479, 'G']].

At 945 s:

- v47110: :1653176512_3_0, position 15.01 m, wait 202 s; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 537.476026063, 'r']].
- v64424: :1653176512_1_1, position 24.14 m, wait 175 s; near leader → v51592; stationary response foe → v7638; stationary response foe → v54707; stationary response foe → v47110; next light [['joinedS_1653176512_200778676', 10, 7.61678435717, 'y']].
- v51592: -356298468_1, position 0.08 m, wait 177 s; stationary response foe → v8386; next light [['joinedS_1653176512_200778676', 10, 0.115705103847, 'y']].
- v7638: :1653176512_3_0, position 0.01 m, wait 198 s; near leader → v54707; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 552.478146985, 'r']].
- v54707: :1653176512_3_0, position 7.51 m, wait 200 s; near leader → v47110; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 544.97707105, 'r']].
- v81631: :1653176512_3_1, position 5.15 m, wait 194 s; near leader → v19581; next light [['GS_cluster_4265853627_4265853628', 7, 547.341402439, 'r']].
- v64400: :1653176512_3_1, position 20.15 m, wait 199 s; no candidate from these queries; next light [['GS_cluster_4265853627_4265853628', 7, 532.339313856, 'r']].
- v19581: :1653176512_3_1, position 12.65 m, wait 195 s; near leader → v64400; next light [['GS_cluster_4265853627_4265853628', 7, 539.840314479, 'r']].

At 1040 s:

- v47110: :1653176512_3_0, position 15.01 m, wait 297 s; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 537.476026063, 'r']].
- v64424: :1653176512_1_1, position 24.14 m, wait 270 s; near leader → v51592; stationary response foe → v7638; stationary response foe → v54707; stationary response foe → v47110; next light [['joinedS_1653176512_200778676', 10, 7.61678435717, 'G']].
- v51592: -356298468_1, position 0.08 m, wait 272 s; near leader → v52026; stationary response foe → v8386; reverse query: this car yields to neighbour → v22285; next light [['joinedS_1653176512_200778676', 10, 0.115705103847, 'G']].
- v7638: :1653176512_3_0, position 0.01 m, wait 293 s; near leader → v54707; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 552.478146985, 'r']].
- v54707: :1653176512_3_0, position 7.51 m, wait 295 s; near leader → v47110; stationary crossing occupant → v64424; next light [['GS_cluster_4265853627_4265853628', 6, 544.97707105, 'r']].
- v81631: :1653176512_3_1, position 5.15 m, wait 289 s; near leader → v19581; next light [['GS_cluster_4265853627_4265853628', 7, 547.341402439, 'r']].
- v64400: :1653176512_3_1, position 20.15 m, wait 294 s; no candidate from these queries; next light [['GS_cluster_4265853627_4265853628', 7, 532.339313856, 'r']].
- v19581: :1653176512_3_1, position 12.65 m, wait 290 s; near leader → v64400; next light [['GS_cluster_4265853627_4265853628', 7, 539.840314479, 'r']].


### bad N_s7/chance2000_19

Paired with N_s7/chance2000_19. Full route demand matches: bad reference.
Replay validation: 5 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v37173, onset 555, lane :200778676_3_1, censored = True.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -356298468 → -356298472: 9
- 1553860617 → -356298468: 9
- 1553860617 → 134370583: 1
- 356298468 → 134370583: 7
- 356298468 → 356298474: 7
- 356298472 → 356298468: 16
- 356298476#1 → 81528745#0: 71
- 81528773#4 → -356298468: 1
- 81528773#4 → 134370583: 2

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{"(False, False, True, 'r')": 14}`

At 575 s (first persistent stop):

- v37173: :200778676_3_1, position 21.04 m, wait 20 s; stationary response foe → v56536; stationary response foe → v61751; stationary response foe → v47566; next light [['joinedS_1653176512_200778676', 8, 0.317523747324, 'r']].
- v56536: :200778676_5_0, position 5.33 m, wait 10 s; no candidate from these queries; next light [].
- v61751: :200778676_5_1, position 4.33 m, wait 7 s; no candidate from these queries; next light [].
- v47566: :200778676_5_2, position 1.73 m, wait 9 s; no candidate from these queries; next light [].

At 594 s:

- v65071: 356298476#1_0, position 22.60 m, wait 20 s; near leader → v56536; next light [['joinedS_1653176512_200778676', 14, 1.00102915013, 'r']].
- v56536: :200778676_5_0, position 5.33 m, wait 29 s; no candidate from these queries; next light [].

At 596 s:

- v55208: 356298476#1_0, position 15.10 m, wait 20 s; near leader → v65071; next light [['joinedS_1653176512_200778676', 14, 8.50204779, 'r']].
- v65071: 356298476#1_0, position 22.60 m, wait 22 s; no candidate from these queries; next light [].

At 740 s:

- v36173: :1653176512_3_1, position 20.15 m, wait 50 s; no candidate from these queries; next light [['GS_cluster_4265853627_4265853628', 7, 532.339329695, 'G']].

At 790 s:

- v36173: :1653176512_3_1, position 20.15 m, wait 100 s; no candidate from these queries; next light [['GS_cluster_4265853627_4265853628', 7, 532.339329695, 'r']].

At 890 s:

- v36173: :1653176512_3_1, position 20.15 m, wait 200 s; no candidate from these queries; next light [['GS_cluster_4265853627_4265853628', 7, 532.339329695, 'r']].

At 985 s:

- v36173: :1653176512_3_1, position 20.15 m, wait 295 s; no candidate from these queries; next light [['GS_cluster_4265853627_4265853628', 7, 532.339329695, 'r']].


### good N_s7/chance1000_16

Paired with N_s7/chance1000_20. Full route demand matches: False.
Replay validation: 3 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v65071, onset 579, lane 356298476#1_0, censored = True.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -356298468 → -356298472: 40
- -356298468 → 81528745#0: 3
- 1553860617 → -356298468: 38
- 1553860617 → 134370583: 3
- 356298468 → 134370583: 7
- 356298468 → 356298474: 17
- 356298472 → 356298468: 25
- 356298476#1 → 81528745#0: 75
- 81528773#4 → -356298468: 4
- 81528773#4 → 134370583: 24

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 625 s (first persistent stop):

- v65071: 356298476#1_0, position 22.60 m, wait 46 s; no candidate from these queries; next light [['joinedS_1653176512_200778676', 14, 1.00105240698, 'r']].


### good N_s7/chance2000_17

Paired with N_s7/chance1000_17. Full route demand matches: True.
Replay validation: 1 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v41224, onset 532, lane 81528773#4_2, censored = True.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -356298468 → -356298472: 40
- -356298468 → 81528745#0: 3
- 1553860617 → -356298468: 36
- 1553860617 → 134370583: 2
- 356298468 → 134370583: 9
- 356298468 → 356298474: 23
- 356298472 → 356298468: 31
- 356298476#1 → 356298468: 1
- 356298476#1 → 81528745#0: 60
- 81528773#4 → -356298468: 7
- 81528773#4 → 134370583: 20

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 552 s (first persistent stop):

- v41224: 81528773#4_2, position 21.74 m, wait 20 s; no candidate from these queries; next light [['joinedS_1653176512_200778676', 5, 1.00102926645, 'r']].


### good N_s7/day_019

Paired with N_s7/chance2000_19. Full route demand matches: True.
Replay validation: 1 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v66558, onset 538, lane 356298476#1_0, censored = True.

Actual completed movement observations in this window (boundary arrivals can be missed):

- -356298468 → -356298472: 36
- -356298468 → 81528745#0: 3
- 1553860617 → -356298468: 35
- 1553860617 → 134370583: 4
- 356298468 → 134370583: 10
- 356298468 → 356298474: 22
- 356298472 → 356298468: 31
- 356298476#1 → 356298468: 1
- 356298476#1 → 81528745#0: 61
- 81528773#4 → -356298468: 4
- 81528773#4 → 134370583: 21

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 575 s (first persistent stop):

- v66558: 356298476#1_0, position 22.60 m, wait 37 s; no candidate from these queries; next light [['joinedS_1653176512_200778676', 14, 1.0010276841, 'r']].

## zaluu

| Role / morning | Window, s | First lift in named group | First 100 s stop: car / onset | Max cars waiting 20 s |
|---|---|---|---|---:|
| bad N_s42/chance1000_20 | 859.0–1299.0 | v30803 / 1279.0 / yield | v30803 / 979 | 65 |
| bad N_s42/chance2000_18 | 711.0–1151.0 | v83656 / 1131.0 / wrong lane | v83656 / 831 | 63 |
| bad N_s7/day_016 | 1061.0–1501.0 | v50218 / 1481.0 / yield | v50218 / 1181 | 54 |
| good N_s42/chance1000_18 | 711.0–1151.0 | none | none | 1 |
| good N_s42/chance2000_20 | 859.0–1299.0 | none | none | 1 |
| good N_s7/chance1000_16 | 1061.0–1501.0 | none | none | 3 |

### bad N_s42/chance1000_20

Paired with N_s42/chance1000_20. Full route demand matches: bad reference.
Replay validation: 8 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v30803, onset 979, lane 159026667#2_1, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- 134128746#0 → 134128746#1: 16
- 134128746#0 → 159026667#3: 10
- 134128746#1 → 58487153#6: 5
- 134128746#1 → 90810958#2: 9
- 159026667#1~1 → 159026667#2: 1
- 159026667#1~1 → 226346896#2: 3
- 159026667#2 → 159026667#3: 2
- 226346896#1 → 159026667#2: 2
- 226346896#1 → 226346896#2: 18
- 58487153#4~1 → 226346896#1: 7
- 58487153#4~1 → 58487153#6: 6
- 90810958#0~2 → 226346896#1: 14
- 90810958#0~2 → 90810958#2: 15

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{"(False, True, True, 'm')": 45, "(False, False, True, 'm')": 12}`

At 999 s (first persistent stop):

- v30803: 159026667#2_1, position 0.10 m, wait 20 s; near leader → v38867; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 6.89101607175, 'r']].
- v38867: :8708814706_1_1, position 12.65 m, wait 7 s; no candidate from these queries; next light [].

At 999 s:

- v30803: 159026667#2_1, position 0.10 m, wait 20 s; near leader → v38867; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 6.89101607175, 'r']].
- v38867: :8708814706_1_1, position 12.65 m, wait 7 s; no candidate from these queries; next light [].

At 1001 s:

- v44509: :8708814705_5_1, position 5.02 m, wait 20 s; near leader → v30803; stationary response foe → v50221; stationary response foe → v47695; stationary response foe → v55578; next light [['joinedS_1054352774_cluster_318126753_804743254_804743279_804743361', 23, 576.448804613, 'r']].
- v30803: 159026667#2_1, position 0.10 m, wait 22 s; no candidate from these queries; next light [].
- v50221: :8708814705_0_0, position 0.62 m, wait 5 s; no candidate from these queries; next light [].
- v47695: 58487153#4~1_2, position 412.95 m, wait 6 s; no candidate from these queries; next light [].
- v55578: :cluster_1054352853_200778875_2351898127_2351898128_3_0, position 0.71 m, wait 7 s; no candidate from these queries; next light [].
- v34313: :cluster_1054352853_200778875_2351898127_2351898128_3_0, position 8.21 m, wait 9 s; no candidate from these queries; next light [].

At 1030 s:

- v30803: 159026667#2_1, position 0.10 m, wait 51 s; near leader → v82328; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 6.89101607175, 'G']].
- v82328: :8708814706_1_1, position 5.15 m, wait 16 s; no candidate from these queries; next light [].

At 1080 s:

- v30803: 159026667#2_1, position 0.10 m, wait 101 s; near leader → v6761; reverse query: this car yields to neighbour → v24278; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 6.89101607175, 'r']].
- v6761: :8708814706_1_1, position 5.24 m, wait 39 s; near leader → v38867; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 8.41033720169, 'r']].
- v24278: 134128746#0_1, position 75.46 m, wait 37 s; near leader → v6761; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 15.91134111, 'r']].
- v38867: :8708814706_1_1, position 12.74 m, wait 88 s; no candidate from these queries; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 0.909332740021, 'r']].

At 1180 s:

- v30803: 159026667#2_1, position 0.10 m, wait 201 s; near leader → v6761; reverse query: this car yields to neighbour → v24278; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 6.89101607175, 'r']].
- v6761: :8708814706_1_1, position 5.24 m, wait 139 s; near leader → v38867; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 8.41033720169, 'r']].
- v24278: 134128746#0_1, position 75.46 m, wait 137 s; near leader → v6761; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 15.91134111, 'r']].
- v38867: :8708814706_1_1, position 12.74 m, wait 188 s; no candidate from these queries; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 0.909332740021, 'r']].

At 1275 s:

- v30803: 159026667#2_1, position 0.10 m, wait 296 s; near leader → v6761; reverse query: this car yields to neighbour → v24278; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 6.89101607175, 'r']].
- v6761: :8708814706_1_1, position 5.24 m, wait 234 s; near leader → v38867; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 8.41033720169, 'r']].
- v24278: 134128746#0_1, position 75.46 m, wait 232 s; near leader → v6761; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 15.91134111, 'r']].
- v38867: :8708814706_1_1, position 12.74 m, wait 283 s; no candidate from these queries; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 0.909332740021, 'r']].


### bad N_s42/chance2000_18

Paired with N_s42/chance2000_18. Full route demand matches: bad reference.
Replay validation: 4 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v83656, onset 831, lane 226346896#1_0, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- 134128746#0 → 134128746#1: 14
- 134128746#0 → 159026667#3: 6
- 134128746#1 → 58487153#6: 5
- 134128746#1 → 90810958#2: 10
- 159026667#1~1 → 159026667#2: 6
- 159026667#1~1 → 226346896#2: 6
- 159026667#2 → 134128746#1: 1
- 159026667#2 → 159026667#3: 4
- 226346896#1 → 159026667#2: 1
- 226346896#1 → 226346896#2: 9
- 58487153#4~1 → 226346896#1: 4
- 58487153#4~1 → 58487153#6: 9
- 90810958#0~2 → 226346896#1: 9
- 90810958#0~2 → 90810958#2: 23

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 851 s (first persistent stop):

- v83656: 226346896#1_0, position 0.19 m, wait 20 s; no candidate from these queries; next light [].

At 851 s:

- v83656: 226346896#1_0, position 0.19 m, wait 20 s; no candidate from these queries; next light [].

At 854 s:

- v44509: 159026667#2_1, position 0.10 m, wait 20 s; no candidate from these queries; next light [['joinedS_1054352774_cluster_318126753_804743254_804743279_804743361', 23, 568.851039943, 'G']].

At 880 s:

- v83656: 226346896#1_0, position 0.19 m, wait 49 s; no candidate from these queries; next light [].

At 930 s:

- v83656: 226346896#1_0, position 0.19 m, wait 99 s; no candidate from these queries; next light [].

At 1030 s:

- v83656: 226346896#1_0, position 0.19 m, wait 199 s; no candidate from these queries; next light [].

At 1125 s:

- v83656: 226346896#1_0, position 0.19 m, wait 294 s; no candidate from these queries; next light [].


### bad N_s7/day_016

Paired with N_s7/day_016. Full route demand matches: bad reference.
Replay validation: 7 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v50218, onset 1181, lane 159026667#2_1, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- 134128746#0 → 134128746#1: 21
- 134128746#0 → 159026667#3: 9
- 134128746#1 → 58487153#6: 12
- 134128746#1 → 90810958#2: 9
- 159026667#1~1 → 159026667#2: 4
- 159026667#1~1 → 226346896#2: 9
- 159026667#2 → 134128746#1: 1
- 159026667#2 → 159026667#3: 2
- 226346896#1 → 159026667#2: 1
- 226346896#1 → 226346896#2: 21
- 58487153#4~1 → 226346896#1: 8
- 58487153#4~1 → 58487153#6: 16
- 90810958#0~2 → 226346896#1: 16
- 90810958#0~2 → 90810958#2: 23

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{"(False, False, True, 'm')": 5, "(False, True, True, 'm')": 52}`

At 1201 s (first persistent stop):

- v50218: 159026667#2_1, position 0.10 m, wait 20 s; near leader → v25765; next light [['cluster_1054352853_200778875_2351898127_2351898128', 5, 6.89109322751, 'r']].
- v25765: :8708814706_1_1, position 7.38 m, wait 0 s; no candidate from these queries; next light [].

At 1201 s:

- v50218: 159026667#2_1, position 0.10 m, wait 20 s; near leader → v25765; next light [['cluster_1054352853_200778875_2351898127_2351898128', 5, 6.89109322751, 'r']].
- v25765: :8708814706_1_1, position 7.38 m, wait 0 s; no candidate from these queries; next light [].

At 1225 s:

- v47889: 226346896#1_1, position 0.02 m, wait 20 s; no candidate from these queries; next light [['6030025292', 2, 513.5163521, 'y']].

At 1230 s:

- v50218: 159026667#2_1, position 0.10 m, wait 49 s; near leader → v23675; next light [['cluster_1054352853_200778875_2351898127_2351898128', 5, 6.89109322751, 'G']].
- v23675: :cluster_1054352853_200778875_2351898127_2351898128_6_0, position 0.35 m, wait 12 s; no candidate from these queries; next light [].

At 1280 s:

- v50218: 159026667#2_1, position 0.10 m, wait 99 s; near leader → v23675; stationary response foe → v84331; reverse query: this car yields to neighbour → v49465; next light [['cluster_1054352853_200778875_2351898127_2351898128', 5, 6.89109322751, 'G']].
- v23675: :cluster_1054352853_200778875_2351898127_2351898128_6_0, position 0.35 m, wait 62 s; near leader → v25765; next light [['2371479928', 7, 614.821710201, 'y']].
- v84331: :cluster_1054352853_200778875_2351898127_2351898128_9_1, position 0.75 m, wait 10 s; no candidate from these queries; next light [].
- v49465: 134128746#0_1, position 76.72 m, wait 33 s; near leader → v23675; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 14.651061379, 'G']].
- v25765: :cluster_1054352853_200778875_2351898127_2351898128_6_0, position 7.85 m, wait 64 s; no candidate from these queries; next light [['2371479928', 7, 607.600662749, 'y']].

At 1380 s:

- v50218: 159026667#2_1, position 0.10 m, wait 199 s; near leader → v23675; stationary response foe → v17958; stationary response foe → v8635; stationary response foe → v16732; next light [['cluster_1054352853_200778875_2351898127_2351898128', 5, 6.89109322751, 'r']].
- v23675: :cluster_1054352853_200778875_2351898127_2351898128_6_0, position 0.35 m, wait 162 s; near leader → v25765; next light [['2371479928', 7, 614.821710201, 'r']].
- v17958: 90810958#0~2_1, position 50.28 m, wait 52 s; near leader → v8635; stationary crossing occupant → v62134; next light [['cluster_1054352853_200778875_2351898127_2351898128', 10, 28.8708713629, 'G']].
- v8635: 90810958#0~2_1, position 57.78 m, wait 56 s; near leader → v5911; stationary crossing occupant → v62134; next light [['cluster_1054352853_200778875_2351898127_2351898128', 10, 21.3665805713, 'G']].
- v16732: 90810958#0~2_1, position 72.79 m, wait 73 s; near leader → v84331; stationary crossing occupant → v62134; next light [['cluster_1054352853_200778875_2351898127_2351898128', 10, 6.35557302525, 'G']].
- v5911: 90810958#0~2_1, position 65.29 m, wait 58 s; near leader → v16732; stationary crossing occupant → v62134; next light [['cluster_1054352853_200778875_2351898127_2351898128', 10, 13.8610264365, 'G']].
- v84331: :cluster_1054352853_200778875_2351898127_2351898128_9_1, position 1.15 m, wait 110 s; stationary crossing occupant → v62134; next light [['joinedS_1054352774_cluster_318126753_804743254_804743279_804743361', 24, 576.519354313, 'r']].
- v77550: 90810958#0~2_1, position 42.77 m, wait 8 s; no candidate from these queries; next light [].

At 1475 s:

- v50218: 159026667#2_1, position 0.10 m, wait 294 s; near leader → v23675; stationary response foe → v17958; stationary response foe → v8635; stationary response foe → v16732; next light [['cluster_1054352853_200778875_2351898127_2351898128', 5, 6.89109322751, 'r']].
- v23675: :cluster_1054352853_200778875_2351898127_2351898128_6_0, position 0.35 m, wait 257 s; near leader → v25765; next light [['2371479928', 7, 614.821710201, 'r']].
- v17958: 90810958#0~2_1, position 50.60 m, wait 147 s; near leader → v8635; stationary crossing occupant → v62134; next light [['cluster_1054352853_200778875_2351898127_2351898128', 10, 28.5496602601, 'G']].
- v8635: 90810958#0~2_1, position 58.11 m, wait 151 s; near leader → v5911; stationary crossing occupant → v62134; next light [['cluster_1054352853_200778875_2351898127_2351898128', 10, 21.0366844621, 'G']].
- v16732: 90810958#0~2_1, position 73.12 m, wait 168 s; near leader → v84331; stationary crossing occupant → v62134; next light [['cluster_1054352853_200778875_2351898127_2351898128', 10, 6.02601842143, 'G']].
- v5911: 90810958#0~2_1, position 65.62 m, wait 153 s; near leader → v16732; stationary crossing occupant → v62134; next light [['cluster_1054352853_200778875_2351898127_2351898128', 10, 13.5311990121, 'G']].
- v84331: :cluster_1054352853_200778875_2351898127_2351898128_9_1, position 1.48 m, wait 205 s; stationary crossing occupant → v62134; next light [['joinedS_1054352774_cluster_318126753_804743254_804743279_804743361', 24, 576.190358562, 'r']].
- v77550: 90810958#0~2_1, position 43.09 m, wait 103 s; near leader → v17958; stationary crossing occupant → v62134; next light [['cluster_1054352853_200778875_2351898127_2351898128', 10, 36.0584032137, 'G']].


### good N_s42/chance1000_18

Paired with N_s42/chance2000_18. Full route demand matches: True.
Replay validation: 1 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v59890, onset 1040, lane 159026667#1~1_1, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- 134128746#0 → 134128746#1: 32
- 134128746#0 → 159026667#3: 7
- 134128746#1 → 58487153#6: 20
- 134128746#1 → 90810958#2: 12
- 159026667#1~1 → 159026667#2: 7
- 159026667#1~1 → 226346896#2: 4
- 159026667#2 → 134128746#1: 2
- 159026667#2 → 159026667#3: 8
- 226346896#1 → 159026667#2: 3
- 226346896#1 → 226346896#2: 54
- 58487153#4~1 → 226346896#1: 23
- 58487153#4~1 → 58487153#6: 5
- 90810958#0~2 → 226346896#1: 34
- 90810958#0~2 → 90810958#2: 41

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 1060 s (first persistent stop):

- v59890: 159026667#1~1_1, position 79.59 m, wait 20 s; no candidate from these queries; next light [['joinedS_1054352774_cluster_318126753_804743254_804743279_804743361', 23, 581.571097676, 'G']].


### good N_s42/chance2000_20

Paired with N_s42/chance1000_20. Full route demand matches: True.
Replay validation: 1 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v8635, onset 1242, lane 90810958#0~2_0, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- 134128746#0 → 134128746#1: 33
- 134128746#0 → 159026667#3: 10
- 134128746#1 → 58487153#6: 27
- 134128746#1 → 90810958#2: 8
- 159026667#1~1 → 159026667#2: 3
- 159026667#1~1 → 226346896#2: 7
- 159026667#2 → 134128746#1: 2
- 159026667#2 → 159026667#3: 6
- 226346896#1 → 159026667#2: 5
- 226346896#1 → 226346896#2: 53
- 58487153#4~1 → 226346896#1: 20
- 58487153#4~1 → 58487153#6: 7
- 90810958#0~2 → 226346896#1: 37
- 90810958#0~2 → 90810958#2: 47

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 1262 s (first persistent stop):

- v8635: 90810958#0~2_0, position 78.15 m, wait 20 s; no candidate from these queries; next light [['cluster_1054352853_200778875_2351898127_2351898128', 9, 1.00105914687, 'r']].


### good N_s7/chance1000_16

Paired with N_s7/day_016. Full route demand matches: True.
Replay validation: 3 equal city-wide lift events; empty prefix = False.
First observed 20 s stop: v66319, onset 1080, lane 159026667#1~1_1, censored = False.

Actual completed movement observations in this window (boundary arrivals can be missed):

- 134128746#0 → 134128746#1: 41
- 134128746#0 → 159026667#3: 7
- 134128746#1 → 58487153#6: 35
- 134128746#1 → 90810958#2: 9
- 159026667#1~1 → 159026667#2: 11
- 159026667#1~1 → 226346896#2: 10
- 159026667#2 → 134128746#1: 4
- 159026667#2 → 159026667#3: 11
- 226346896#1 → 159026667#2: 4
- 226346896#1 → 226346896#2: 42
- 58487153#4~1 → 226346896#1: 15
- 58487153#4~1 → 58487153#6: 15
- 90810958#0~2 → 226346896#1: 31
- 90810958#0~2 → 90810958#2: 33

Requested-link query counts, `(priority, open at limit speed, foe present, state)`:
`{}`

At 1100 s (first persistent stop):

- v66319: 159026667#1~1_1, position 79.59 m, wait 20 s; no candidate from these queries; next light [['cluster_1054352853_200778875_2351898127_2351898128', 6, 19.6110609209, 'G']].

