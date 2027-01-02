# Results of the provisional-light SOFTWARE TESTS

**Note, 2 January 2027: these are round-1 results. Their rule also rejects an unchanged map, so read REJECTED and
WITHHELD as CANNOT TELL. See the summary in README.md for round 2.**

VERIFIED (evidence/runs.csv.gz, comparisons.csv.gz and admission.json):
700 completed local runs; matrix COMPLETE.

No simulation has passed an exam. These are not measured city traffic.
Each family uses its learned day 20 and five SUMO seeds; these are not
independent mornings. N (building ends) is experimental; D (main-road
ends) is the development reference (VERIFIED ../../DECISIONS.md).

All timing is ASSUMED and remains UNKNOWN on the street. Locations are
MAPPED candidates for REPORTED lights, not street observations. Delay
does not reject a light. The safety comparison records new collision
streams, recorded overlap streams and queued movements with no discharge.
Unknown collision context is INCONCLUSIVE. R28/R40 also require local
place confirmation, regardless of any software outcome.

| Candidate | Rule | Alternative | Place | Handover |
|---|---|---|---|---|
| R16 | REJECTED faults; 19/20 fault pairs | REJECTED faults; 20/20 fault pairs | sure | WITHHELD |
| R28 | REJECTED faults; 6/20 fault pairs | REJECTED faults; 3/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R28_12057347771 | REJECTED faults; 10/20 fault pairs | REJECTED structural gate; 0/0 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R28_13068207351 | REJECTED faults; 5/20 fault pairs | REJECTED faults; 9/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R28_13068207352 | REJECTED faults; 6/20 fault pairs | REJECTED faults; 11/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R28_13068207355 | REJECTED faults; 7/20 fault pairs | REJECTED faults; 9/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R28_13915121015 | REJECTED faults; 6/20 fault pairs | REJECTED faults; 7/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R28_8887372675 | REJECTED faults; 8/20 fault pairs | REJECTED faults; 7/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R28_8887372690 | REJECTED faults; 5/20 fault pairs | REJECTED faults; 10/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R40 | REJECTED faults; 20/20 fault pairs | REJECTED faults; 18/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R40_2097040872 | REJECTED faults; 20/20 fault pairs | REJECTED faults; 20/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R40_2098139380 | REJECTED faults; 20/20 fault pairs | REJECTED faults; 20/20 fault pairs; same phases as rule | ambiguous; local confirmation required | WITHHELD |
| R40_2531768553 | REJECTED faults; 19/20 fault pairs | REJECTED faults; 19/20 fault pairs; same phases as rule | ambiguous; local confirmation required | WITHHELD |
| R40_456720817 | REJECTED faults; 20/20 fault pairs | REJECTED faults; 20/20 fault pairs | ambiguous; local confirmation required | WITHHELD |
| R40_8647328634 | REJECTED faults; 19/20 fault pairs | REJECTED faults; 19/20 fault pairs; same phases as rule | ambiguous; local confirmation required | WITHHELD |
| R43 | REJECTED faults; 20/20 fault pairs | REJECTED faults; 20/20 fault pairs | inferred; highly probable light | WITHHELD |

VERIFIED scheduled exposure (exposure.csv.gz): zero crossing visits are
a null test for that site/family, not evidence of safety or improvement.
The surrounding cut-out still runs with every scheduled local visit.

| Candidate | Family | Cut-out visits | Crossing visits |
|---|---|---:|---:|
| R16 | N_s42 | 4338 | 1398 |
| R16 | N_s7 | 4366 | 1379 |
| R16 | D_s42 | 3756 | 1903 |
| R16 | D_s7 | 3739 | 1878 |
| R28 | N_s42 | 764 | 326 |
| R28 | N_s7 | 761 | 314 |
| R28 | D_s42 | 632 | 0 |
| R28 | D_s7 | 616 | 2 |
| R28_12057347771 | N_s42 | 764 | 334 |
| R28_12057347771 | N_s7 | 761 | 322 |
| R28_12057347771 | D_s42 | 632 | 482 |
| R28_12057347771 | D_s7 | 616 | 440 |
| R28_13068207351 | N_s42 | 764 | 323 |
| R28_13068207351 | N_s7 | 761 | 312 |
| R28_13068207351 | D_s42 | 632 | 482 |
| R28_13068207351 | D_s7 | 616 | 440 |
| R28_13068207352 | N_s42 | 764 | 320 |
| R28_13068207352 | N_s7 | 761 | 308 |
| R28_13068207352 | D_s42 | 632 | 482 |
| R28_13068207352 | D_s7 | 616 | 440 |
| R28_13068207355 | N_s42 | 764 | 356 |
| R28_13068207355 | N_s7 | 761 | 346 |
| R28_13068207355 | D_s42 | 632 | 482 |
| R28_13068207355 | D_s7 | 616 | 440 |
| R28_13915121015 | N_s42 | 764 | 339 |
| R28_13915121015 | N_s7 | 761 | 326 |
| R28_13915121015 | D_s42 | 632 | 482 |
| R28_13915121015 | D_s7 | 616 | 440 |
| R28_8887372675 | N_s42 | 764 | 165 |
| R28_8887372675 | N_s7 | 761 | 148 |
| R28_8887372675 | D_s42 | 632 | 10 |
| R28_8887372675 | D_s7 | 616 | 14 |
| R28_8887372690 | N_s42 | 764 | 343 |
| R28_8887372690 | N_s7 | 761 | 332 |
| R28_8887372690 | D_s42 | 632 | 482 |
| R28_8887372690 | D_s7 | 616 | 440 |
| R40 | N_s42 | 4056 | 2215 |
| R40 | N_s7 | 4078 | 2237 |
| R40 | D_s42 | 3344 | 2013 |
| R40 | D_s7 | 3465 | 2143 |
| R40_2097040872 | N_s42 | 4056 | 1118 |
| R40_2097040872 | N_s7 | 4078 | 1167 |
| R40_2097040872 | D_s42 | 3344 | 914 |
| R40_2097040872 | D_s7 | 3465 | 966 |
| R40_2098139380 | N_s42 | 4056 | 1104 |
| R40_2098139380 | N_s7 | 4078 | 1162 |
| R40_2098139380 | D_s42 | 3344 | 954 |
| R40_2098139380 | D_s7 | 3465 | 1001 |
| R40_2531768553 | N_s42 | 4056 | 1137 |
| R40_2531768553 | N_s7 | 4078 | 1116 |
| R40_2531768553 | D_s42 | 3344 | 813 |
| R40_2531768553 | D_s7 | 3465 | 852 |
| R40_456720817 | N_s42 | 4056 | 1159 |
| R40_456720817 | N_s7 | 4078 | 1126 |
| R40_456720817 | D_s42 | 3344 | 1109 |
| R40_456720817 | D_s7 | 3465 | 1148 |
| R40_8647328634 | N_s42 | 4056 | 1075 |
| R40_8647328634 | N_s7 | 4078 | 1127 |
| R40_8647328634 | D_s42 | 3344 | 954 |
| R40_8647328634 | D_s7 | 3465 | 1001 |
| R43 | N_s42 | 2565 | 1944 |
| R43 | N_s7 | 2558 | 1957 |
| R43 | D_s42 | 2557 | 1742 |
| R43 | D_s7 | 2551 | 1730 |

The ranges below are the minimum–maximum across the five fixed seeds,
not confidence intervals. Both delays are per scheduled cut-out visit.
Unfinished visits give observed lower bounds; eventual delay is UNKNOWN.
Waiting outside is included, never discarded. These entrances and open
boundaries do not reproduce city feedback. Compare rows only within the
same report/family/seed and use the raw paired table for faults.

| Candidate / no-light area | Case | Family | Runs | Waiting to enter (departDelay), s | Delay on road (timeLoss), s | Visits standing >=300 s | Collisions |
|---|---|---|---:|---:|---:|---:|---:|
| R16 | alternative | D_s42 | 5 | 0.47–1.31 | 102.20–145.43 | 6.00–24.00 | 8.00–14.00 |
| R16 | alternative | D_s7 | 5 | 0.38–0.40 | 86.32–121.70 | 0.00–15.00 | 6.00–10.00 |
| R16 | alternative | N_s42 | 5 | 31.93–41.63 | 378.61–399.38 | 233.00–270.00 | 4.00–11.00 |
| R16 | alternative | N_s7 | 5 | 0.50–0.57 | 66.50–71.77 | 0.00–0.00 | 2.00–9.00 |
| R16 | none | D_s42 | 5 | 0.47–0.48 | 40.15–47.51 | 0.00–2.00 | 7.00–18.00 |
| R16 | none | D_s7 | 5 | 0.39–0.42 | 40.25–41.91 | 0.00–0.00 | 6.00–8.00 |
| R16 | none | N_s42 | 5 | 0.36–0.37 | 37.27–49.31 | 0.00–15.00 | 8.00–14.00 |
| R16 | none | N_s7 | 5 | 0.37–0.39 | 36.62–37.91 | 0.00–0.00 | 4.00–6.00 |
| R16 | rule | D_s42 | 5 | 0.46–0.49 | 43.48–52.98 | 0.00–1.00 | 11.00–21.00 |
| R16 | rule | D_s7 | 5 | 0.39–0.40 | 42.58–44.31 | 0.00–0.00 | 4.00–10.00 |
| R16 | rule | N_s42 | 5 | 0.36–0.38 | 39.08–44.62 | 0.00–7.00 | 4.00–13.00 |
| R16 | rule | N_s7 | 5 | 0.36–0.37 | 39.51–40.25 | 0.00–0.00 | 1.00–7.00 |
| R28 | alternative | D_s42 | 5 | 0.10–0.11 | 11.56–12.29 | 0.00–0.00 | 0.00–0.00 |
| R28 | alternative | D_s7 | 5 | 0.10–0.12 | 12.29–12.92 | 0.00–0.00 | 0.00–1.00 |
| R28 | alternative | N_s42 | 5 | 0.08–0.09 | 37.13–38.69 | 0.00–0.00 | 0.00–2.00 |
| R28 | alternative | N_s7 | 5 | 0.19–0.20 | 38.59–39.39 | 0.00–0.00 | 0.00–0.00 |
| R28 | none | D_s42 | 5 | 0.10–0.11 | 11.56–12.29 | 0.00–0.00 | 0.00–0.00 |
| R28 | none | D_s7 | 5 | 0.10–0.12 | 12.33–12.76 | 0.00–0.00 | 0.00–1.00 |
| R28 | none | N_s42 | 5 | 0.08–0.09 | 19.64–20.30 | 0.00–0.00 | 0.00–3.00 |
| R28 | none | N_s7 | 5 | 0.14–0.16 | 19.31–20.22 | 0.00–0.00 | 0.00–1.00 |
| R28 | rule | D_s42 | 5 | 0.10–0.11 | 11.56–12.29 | 0.00–0.00 | 0.00–0.00 |
| R28 | rule | D_s7 | 5 | 0.10–0.12 | 12.21–12.75 | 0.00–0.00 | 0.00–1.00 |
| R28 | rule | N_s42 | 5 | 0.08–0.09 | 30.04–31.42 | 0.00–0.00 | 0.00–2.00 |
| R28 | rule | N_s7 | 5 | 0.19–0.20 | 30.40–31.40 | 0.00–0.00 | 0.00–1.00 |
| R28_12057347771 | rule | D_s42 | 5 | 0.10–0.14 | 189.10–190.55 | 0.00–0.00 | 0.00–0.00 |
| R28_12057347771 | rule | D_s7 | 5 | 0.12–0.13 | 141.09–143.91 | 0.00–0.00 | 0.00–0.00 |
| R28_12057347771 | rule | N_s42 | 5 | 0.11–0.12 | 43.37–45.88 | 0.00–0.00 | 0.00–1.00 |
| R28_12057347771 | rule | N_s7 | 5 | 0.14–0.16 | 45.26–46.51 | 0.00–0.00 | 0.00–0.00 |
| R28_13068207351 | alternative | D_s42 | 5 | 0.09–0.11 | 26.89–28.15 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207351 | alternative | D_s7 | 5 | 0.11–0.12 | 26.17–27.46 | 0.00–0.00 | 0.00–0.00 |
| R28_13068207351 | alternative | N_s42 | 5 | 0.12–0.13 | 27.70–29.29 | 0.00–0.00 | 1.00–2.00 |
| R28_13068207351 | alternative | N_s7 | 5 | 0.14–0.15 | 27.29–28.83 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207351 | rule | D_s42 | 5 | 0.09–0.11 | 16.22–17.35 | 0.00–0.00 | 0.00–0.00 |
| R28_13068207351 | rule | D_s7 | 5 | 0.10–0.12 | 16.93–17.83 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207351 | rule | N_s42 | 5 | 0.09–0.12 | 21.53–22.74 | 0.00–0.00 | 1.00–2.00 |
| R28_13068207351 | rule | N_s7 | 5 | 0.14–0.15 | 21.96–22.68 | 0.00–0.00 | 0.00–0.00 |
| R28_13068207352 | alternative | D_s42 | 5 | 0.11–0.12 | 28.56–29.66 | 0.00–0.00 | 0.00–0.00 |
| R28_13068207352 | alternative | D_s7 | 5 | 0.12–0.13 | 27.44–28.85 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207352 | alternative | N_s42 | 5 | 0.09–0.10 | 29.39–30.44 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207352 | alternative | N_s7 | 5 | 0.14–0.15 | 28.30–29.36 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207352 | rule | D_s42 | 5 | 0.09–0.11 | 17.27–17.76 | 0.00–0.00 | 0.00–0.00 |
| R28_13068207352 | rule | D_s7 | 5 | 0.10–0.11 | 16.14–17.10 | 0.00–0.00 | 0.00–2.00 |
| R28_13068207352 | rule | N_s42 | 5 | 0.09–0.09 | 22.19–23.48 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207352 | rule | N_s7 | 5 | 0.15–0.16 | 22.53–22.76 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207355 | alternative | D_s42 | 5 | 0.09–0.11 | 28.26–29.72 | 0.00–0.00 | 0.00–0.00 |
| R28_13068207355 | alternative | D_s7 | 5 | 0.10–0.12 | 26.60–28.62 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207355 | alternative | N_s42 | 5 | 0.09–0.09 | 29.75–30.51 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207355 | alternative | N_s7 | 5 | 0.14–0.15 | 29.02–30.16 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207355 | rule | D_s42 | 5 | 0.09–0.11 | 16.98–17.53 | 0.00–0.00 | 0.00–0.00 |
| R28_13068207355 | rule | D_s7 | 5 | 0.10–0.12 | 16.42–17.34 | 0.00–0.00 | 0.00–1.00 |
| R28_13068207355 | rule | N_s42 | 5 | 0.09–0.10 | 23.00–23.53 | 0.00–0.00 | 0.00–2.00 |
| R28_13068207355 | rule | N_s7 | 5 | 0.14–0.16 | 22.88–23.51 | 0.00–0.00 | 0.00–0.00 |
| R28_13915121015 | alternative | D_s42 | 5 | 0.09–0.11 | 28.05–29.59 | 0.00–0.00 | 0.00–0.00 |
| R28_13915121015 | alternative | D_s7 | 5 | 0.11–0.12 | 27.01–28.41 | 0.00–0.00 | 0.00–1.00 |
| R28_13915121015 | alternative | N_s42 | 5 | 0.09–0.09 | 27.77–29.91 | 0.00–0.00 | 0.00–2.00 |
| R28_13915121015 | alternative | N_s7 | 5 | 0.14–0.15 | 27.92–29.26 | 0.00–0.00 | 0.00–1.00 |
| R28_13915121015 | rule | D_s42 | 5 | 0.09–0.11 | 16.50–17.59 | 0.00–0.00 | 0.00–0.00 |
| R28_13915121015 | rule | D_s7 | 5 | 0.11–0.13 | 16.49–17.05 | 0.00–0.00 | 0.00–1.00 |
| R28_13915121015 | rule | N_s42 | 5 | 0.09–0.09 | 21.74–22.81 | 0.00–0.00 | 0.00–1.00 |
| R28_13915121015 | rule | N_s7 | 5 | 0.14–0.15 | 22.42–22.65 | 0.00–0.00 | 0.00–0.00 |
| R28_8887372675 | alternative | D_s42 | 5 | 0.09–0.11 | 12.57–13.16 | 0.00–0.00 | 0.00–0.00 |
| R28_8887372675 | alternative | D_s7 | 5 | 0.10–0.11 | 13.21–13.83 | 0.00–0.00 | 0.00–0.00 |
| R28_8887372675 | alternative | N_s42 | 5 | 0.09–0.10 | 29.38–30.23 | 0.00–0.00 | 0.00–2.00 |
| R28_8887372675 | alternative | N_s7 | 5 | 0.15–0.17 | 28.43–29.11 | 0.00–0.00 | 0.00–1.00 |
| R28_8887372675 | rule | D_s42 | 5 | 0.09–0.11 | 12.33–12.79 | 0.00–0.00 | 0.00–0.00 |
| R28_8887372675 | rule | D_s7 | 5 | 0.10–0.12 | 13.09–13.62 | 0.00–0.00 | 0.00–1.00 |
| R28_8887372675 | rule | N_s42 | 5 | 0.09–0.10 | 24.85–25.62 | 0.00–0.00 | 0.00–2.00 |
| R28_8887372675 | rule | N_s7 | 5 | 0.14–0.16 | 23.91–24.84 | 0.00–0.00 | 0.00–0.00 |
| R28_8887372690 | alternative | D_s42 | 5 | 0.09–0.11 | 28.52–29.64 | 0.00–0.00 | 0.00–1.00 |
| R28_8887372690 | alternative | D_s7 | 5 | 0.10–0.12 | 27.62–28.60 | 0.00–0.00 | 0.00–1.00 |
| R28_8887372690 | alternative | N_s42 | 5 | 0.08–0.09 | 28.22–29.56 | 0.00–0.00 | 0.00–1.00 |
| R28_8887372690 | alternative | N_s7 | 5 | 0.15–0.15 | 28.30–29.38 | 0.00–0.00 | 0.00–1.00 |
| R28_8887372690 | rule | D_s42 | 5 | 0.09–0.11 | 16.25–17.23 | 0.00–0.00 | 0.00–0.00 |
| R28_8887372690 | rule | D_s7 | 5 | 0.10–0.12 | 16.33–16.84 | 0.00–0.00 | 0.00–0.00 |
| R28_8887372690 | rule | N_s42 | 5 | 0.09–0.09 | 22.19–22.88 | 0.00–0.00 | 0.00–1.00 |
| R28_8887372690 | rule | N_s7 | 5 | 0.14–0.16 | 22.31–22.89 | 0.00–0.00 | 0.00–0.00 |
| R40 | alternative | D_s42 | 5 | 0.60–0.63 | 36.72–37.52 | 0.00–0.00 | 1.00–4.00 |
| R40 | alternative | D_s7 | 5 | 0.70–0.74 | 40.61–41.74 | 0.00–0.00 | 2.00–5.00 |
| R40 | alternative | N_s42 | 5 | 0.83–0.86 | 44.37–46.09 | 0.00–0.00 | 3.00–4.00 |
| R40 | alternative | N_s7 | 5 | 0.78–0.81 | 55.34–57.18 | 0.00–1.00 | 2.00–8.00 |
| R40 | none | D_s42 | 5 | 0.58–0.59 | 19.76–20.31 | 0.00–0.00 | 1.00–3.00 |
| R40 | none | D_s7 | 5 | 0.64–0.66 | 20.53–21.88 | 0.00–0.00 | 0.00–5.00 |
| R40 | none | N_s42 | 5 | 0.83–0.87 | 24.19–25.05 | 0.00–2.00 | 1.00–4.00 |
| R40 | none | N_s7 | 5 | 0.78–0.89 | 25.69–40.97 | 0.00–15.00 | 1.00–5.00 |
| R40 | rule | D_s42 | 5 | 0.60–0.60 | 27.59–28.20 | 0.00–0.00 | 2.00–4.00 |
| R40 | rule | D_s7 | 5 | 0.64–0.66 | 28.46–29.31 | 0.00–0.00 | 1.00–6.00 |
| R40 | rule | N_s42 | 5 | 0.83–0.85 | 30.58–31.84 | 0.00–1.00 | 0.00–4.00 |
| R40 | rule | N_s7 | 5 | 0.78–0.92 | 33.17–60.96 | 0.00–25.00 | 2.00–7.00 |
| R40_2097040872 | alternative | D_s42 | 5 | 0.59–0.60 | 25.31–26.25 | 0.00–0.00 | 2.00–8.00 |
| R40_2097040872 | alternative | D_s7 | 5 | 0.66–0.68 | 26.19–26.60 | 0.00–0.00 | 3.00–6.00 |
| R40_2097040872 | alternative | N_s42 | 5 | 0.83–0.92 | 32.04–34.88 | 5.00–7.00 | 2.00–6.00 |
| R40_2097040872 | alternative | N_s7 | 5 | 0.78–0.84 | 32.60–34.76 | 5.00–6.00 | 1.00–6.00 |
| R40_2097040872 | rule | D_s42 | 5 | 0.58–0.60 | 22.02–23.11 | 0.00–0.00 | 1.00–4.00 |
| R40_2097040872 | rule | D_s7 | 5 | 0.65–0.67 | 22.80–23.13 | 0.00–0.00 | 0.00–5.00 |
| R40_2097040872 | rule | N_s42 | 5 | 0.84–0.85 | 26.28–64.31 | 0.00–49.00 | 1.00–3.00 |
| R40_2097040872 | rule | N_s7 | 5 | 0.78–0.80 | 26.80–32.12 | 0.00–1.00 | 1.00–3.00 |
| R40_2098139380 | alternative | D_s42 | 5 | 0.58–0.59 | 22.27–23.52 | 0.00–0.00 | 0.00–4.00 |
| R40_2098139380 | alternative | D_s7 | 5 | 0.65–0.66 | 23.67–24.50 | 0.00–0.00 | 1.00–3.00 |
| R40_2098139380 | alternative | N_s42 | 5 | 0.83–0.85 | 25.76–33.25 | 0.00–8.00 | 0.00–3.00 |
| R40_2098139380 | alternative | N_s7 | 5 | 0.78–0.79 | 28.18–33.89 | 0.00–8.00 | 0.00–5.00 |
| R40_2098139380 | rule | D_s42 | 5 | 0.58–0.59 | 22.27–23.52 | 0.00–0.00 | 0.00–4.00 |
| R40_2098139380 | rule | D_s7 | 5 | 0.65–0.66 | 23.67–24.50 | 0.00–0.00 | 1.00–3.00 |
| R40_2098139380 | rule | N_s42 | 5 | 0.83–0.85 | 25.76–33.25 | 0.00–8.00 | 0.00–3.00 |
| R40_2098139380 | rule | N_s7 | 5 | 0.78–0.79 | 28.18–33.89 | 0.00–8.00 | 0.00–5.00 |
| R40_2531768553 | alternative | D_s42 | 5 | 0.60–0.60 | 21.89–22.46 | 0.00–0.00 | 0.00–6.00 |
| R40_2531768553 | alternative | D_s7 | 5 | 0.66–0.67 | 22.52–23.64 | 0.00–0.00 | 1.00–5.00 |
| R40_2531768553 | alternative | N_s42 | 5 | 0.82–0.86 | 26.62–38.79 | 0.00–16.00 | 0.00–3.00 |
| R40_2531768553 | alternative | N_s7 | 5 | 0.78–0.79 | 26.24–27.97 | 0.00–0.00 | 1.00–4.00 |
| R40_2531768553 | rule | D_s42 | 5 | 0.60–0.60 | 21.89–22.46 | 0.00–0.00 | 0.00–6.00 |
| R40_2531768553 | rule | D_s7 | 5 | 0.66–0.67 | 22.52–23.64 | 0.00–0.00 | 1.00–5.00 |
| R40_2531768553 | rule | N_s42 | 5 | 0.82–0.86 | 26.62–38.79 | 0.00–16.00 | 0.00–3.00 |
| R40_2531768553 | rule | N_s7 | 5 | 0.78–0.79 | 26.24–27.97 | 0.00–0.00 | 1.00–4.00 |
| R40_456720817 | alternative | D_s42 | 5 | 0.59–0.61 | 30.68–32.34 | 0.00–0.00 | 0.00–4.00 |
| R40_456720817 | alternative | D_s7 | 5 | 0.65–0.67 | 33.09–34.04 | 0.00–0.00 | 0.00–4.00 |
| R40_456720817 | alternative | N_s42 | 5 | 0.82–0.85 | 33.51–34.15 | 0.00–1.00 | 1.00–5.00 |
| R40_456720817 | alternative | N_s7 | 5 | 0.78–0.88 | 34.56–77.80 | 0.00–49.00 | 0.00–5.00 |
| R40_456720817 | rule | D_s42 | 5 | 0.59–0.60 | 27.13–27.86 | 0.00–0.00 | 0.00–4.00 |
| R40_456720817 | rule | D_s7 | 5 | 0.65–0.66 | 28.75–29.22 | 0.00–0.00 | 1.00–2.00 |
| R40_456720817 | rule | N_s42 | 5 | 0.83–0.84 | 29.83–31.47 | 0.00–1.00 | 1.00–3.00 |
| R40_456720817 | rule | N_s7 | 5 | 0.78–0.79 | 30.82–47.49 | 0.00–15.00 | 0.00–6.00 |
| R40_8647328634 | alternative | D_s42 | 5 | 0.58–0.59 | 22.13–23.02 | 0.00–0.00 | 0.00–4.00 |
| R40_8647328634 | alternative | D_s7 | 5 | 0.65–0.66 | 23.88–24.17 | 0.00–0.00 | 2.00–7.00 |
| R40_8647328634 | alternative | N_s42 | 5 | 0.82–0.84 | 26.47–27.27 | 0.00–1.00 | 1.00–3.00 |
| R40_8647328634 | alternative | N_s7 | 5 | 0.78–0.79 | 27.03–28.20 | 0.00–0.00 | 1.00–4.00 |
| R40_8647328634 | rule | D_s42 | 5 | 0.58–0.59 | 22.13–23.02 | 0.00–0.00 | 0.00–4.00 |
| R40_8647328634 | rule | D_s7 | 5 | 0.65–0.66 | 23.88–24.17 | 0.00–0.00 | 2.00–7.00 |
| R40_8647328634 | rule | N_s42 | 5 | 0.82–0.84 | 26.47–27.27 | 0.00–1.00 | 1.00–3.00 |
| R40_8647328634 | rule | N_s7 | 5 | 0.78–0.79 | 27.03–28.20 | 0.00–0.00 | 1.00–4.00 |
| R43 | alternative | D_s42 | 5 | 0.27–0.29 | 106.54–113.45 | 20.00–35.00 | 0.00–0.00 |
| R43 | alternative | D_s7 | 5 | 0.29–0.32 | 116.49–123.71 | 26.00–54.00 | 0.00–0.00 |
| R43 | alternative | N_s42 | 5 | 18.16–26.81 | 167.55–182.30 | 13.00–17.00 | 0.00–2.00 |
| R43 | alternative | N_s7 | 5 | 39.71–65.49 | 179.75–194.93 | 16.00–26.00 | 0.00–1.00 |
| R43 | none | D_s42 | 5 | 0.27–0.28 | 25.35–39.07 | 0.00–1.00 | 0.00–0.00 |
| R43 | none | D_s7 | 5 | 0.29–0.30 | 24.07–28.80 | 0.00–1.00 | 0.00–0.00 |
| R43 | none | N_s42 | 5 | 0.18–0.18 | 29.16–44.64 | 2.00–9.00 | 0.00–3.00 |
| R43 | none | N_s7 | 5 | 0.34–1.08 | 27.79–38.72 | 4.00–10.00 | 0.00–1.00 |
| R43 | rule | D_s42 | 5 | 0.27–0.28 | 24.50–25.54 | 0.00–0.00 | 0.00–1.00 |
| R43 | rule | D_s7 | 5 | 0.30–0.32 | 27.52–30.56 | 0.00–0.00 | 0.00–1.00 |
| R43 | rule | N_s42 | 5 | 0.18–0.19 | 31.77–34.18 | 0.00–0.00 | 0.00–1.00 |
| R43 | rule | N_s7 | 5 | 0.17–0.27 | 32.08–35.59 | 0.00–0.00 | 0.00–0.00 |

VERIFIED: queues.csv.gz retains every monitored approach, including zero
queues, maximum and mean queued cars, longest stop and distinct long-stop
cars. The raw compact records in work/runs also retain lane locations,
lift lanes, per-movement service, input/code fingerprints and censoring.
The separate faults file names each new stream pair, not just totals.

VERIFIED (city_checks.json when present): at most four city pairs are
permitted, solely to check breakage. They cannot show better or worse.
If no light is admitted, zero city demand runs are performed. Full demand,
a street exam, current operation and real programmes remain untested.
