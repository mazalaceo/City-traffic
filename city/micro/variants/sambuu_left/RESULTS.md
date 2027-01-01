# Which conclusions depend on the unknown rule?

VERIFIED SOFTWARE TESTS (evidence/*.json and runs.csv). No simulation has passed an exam.
Real permission, arrow, timing and waiting position remain UNKNOWN. No case is recommended.

VERIFIED cut-out gate NOT ESTABLISHED: only 1 positive control(s); 0 matched. The declared gate did not pass; this is not a population reproduction rate.
A lane match is necessary evidence only; it does not establish the same cause.

| Track / case | blocks | city delay lower, s/car | junction-cohort delay lower, s/car | turners trip lower, s/car | city lifts | site lifts | unfinished | site 300 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D / PERMISSIVE | 2 | 187.333–187.545 | 262.883–275.102 | 606.905–696.647 | 8–10 | 0–0 | 5–5 | 0–0 |
| D / ARROW_8 | 2 | 187.45–205.268 | 276.705–715.914 | 625.667–1027.23 | 13–94 | 0–67 | 5–6 | 0–77 |
| D / ARROW_12 | 2 | 185.045–196.604 | 323.233–329.309 | 627.905–701.176 | 11–12 | 0–9 | 5–5 | 0–9 |
| D / BAN_KEEP | 2 | 184.003–194.389 | 259.28–285.057 | 597–679.294 | 5–29 | 0–0 | 3–5 | 0–0 |
| D / BAN_REUSE | 2 | 184.003–194.389 | 259.28–285.057 | 597–679.294 | 5–29 | 0–0 | 3–5 | 0–0 |
| N / PERMISSIVE | 1 | 254.362–254.362 | 324.854–324.854 | 831.974–831.974 | 47–47 | 3–3 | 65–65 | 3–3 |
| N / ARROW_8 | 1 | 246.945–246.945 | 316.682–316.682 | 842.026–842.026 | 25–25 | 0–0 | 56–56 | 0–0 |
| N / ARROW_12 | 1 | 279.556–279.556 | 624.17–624.17 | 1017.03–1017.03 | 149–149 | 24–24 | 62–62 | 23–23 |
| N / BAN_KEEP | 1 | 244.489–244.489 | 300.71–300.71 | 845.421–845.421 | 26–26 | 0–0 | 55–55 | 0–0 |
| N / BAN_REUSE | 1 | 244.489–244.489 | 300.71–300.71 | 845.421–845.421 | 26–26 | 0–0 | 55–55 | 0–0 |

VERIFIED: BAN_REUSE aliases BAN_KEEP: no exclusive green is freed in this source.
Delay upper bounds are infinite whenever any trip is unfinished or lifted. Per-run
junction-cohort delay and left-turners’ trip time are in runs.csv and run JSON.
Assigned detours and neighbouring-node load changes are in routes_*.json.

| Conclusion | Holds in all cases / only if rule X | Street observation needed |
|---|---|---|
| Existing turn competes for oncoming gaps | PERMISSIVE only, by construction | Watch the left-turn lamp alongside opposing through lamps for a complete cycle |
| Separate service costs other green | Both ASSUMED arrows | Time every phase, including clearance, over several busy cycles |
| Original left-turn users need another path | Both bans, by construction | Observe signs and lane arrows facing the south-west approach |
| Green is freed by removing this permissive turn | False in both bans in this map | Record whether a separate arrow actually exists |
| Model geometry and all other paths stay fixed | All five cases, structural gates | Measure stop lines and where waiting turners stand |
| Clean congestion or city acceptance verdict | CANNOT TELL: checks and censoring apply | First establish the rule and timing; independent model validation remains separate |

ASSUMED descriptive sensitivity rule: case ranges must be strictly disjoint across >=3
complete matched blocks per track. It is not a confidence interval or acceptance test.
VERIFIED D, site_lifts: CANNOT TELL; 2 complete blocks.
VERIFIED D, site_standing_300s: CANNOT TELL; 2 complete blocks.
VERIFIED D, unfinished: CANNOT TELL; 2 complete blocks.
VERIFIED N, site_lifts: CANNOT TELL; 1 complete blocks.
VERIFIED N, site_standing_300s: CANNOT TELL; 1 complete blocks.
VERIFIED N, unfinished: CANNOT TELL; 1 complete blocks.

VERIFIED assigned ban-route changes (same for both ban labels):

| Route morning | affected cars | length change, m/car (min / mean / max) | added neighbouring visits (node: signed count) |
|---|---:|---|---|
| D_42_16 | 17 | -943.9 / -124.3 / 95.4 | {'1707027309': -17, '950346736': -11, 'cluster_1653176526_8049208694': 6} |
| D_7_18 | 21 | -497.1 / -75.2 / 7.1 | {'950346736': -12, '1707027309': -21, 'cluster_1653176526_8049208694': 9} |
| N_42_16 | 38 | -772.6 / 86.9 / 602.8 | {'1707027309': -34, '950346736': -23, 'cluster_1653176526_8049208694': 19, '2496989315': 4} |

VERIFIED observed conditions; these describe recorded SOFTWARE TESTS, with all failures retained:

| Track / condition | Holds in all tested cases / only observed if X / CANNOT TELL |
|---|---|
| D / any site_lifts | CANNOT TELL: only 2 complete matched blocks |
| D / any site_standing_300s | CANNOT TELL: only 2 complete matched blocks |
| D / any unfinished | CANNOT TELL: only 2 complete matched blocks |
| N / any site_lifts | CANNOT TELL: only 1 complete matched blocks |
| N / any site_standing_300s | CANNOT TELL: only 1 complete matched blocks |
| N / any unfinished | CANNOT TELL: only 1 complete matched blocks |

VERIFIED unchanged-city lift replays: 3/3 match supplied logs exactly.

VERIFIED shared check outcomes (each run calls every check unchanged):

- accounting: PASS, 18 runs.
- blocked turns: INCONCLUSIVE, 18 runs.
- city-wide position coverage: INCONCLUSIVE, 12 runs.
- gridlock: INCONCLUSIVE, 14 runs.
- gridlock: PASS, 4 runs.
- overlaps: FAIL, 18 runs.
- slow strangling: FAIL, 8 runs.
- slow strangling: INCONCLUSIVE, 6 runs.
- slow strangling: PASS, 4 runs.
- stuck cars: INCONCLUSIVE, 14 runs.
- stuck cars: PASS, 4 runs.
- traffic lights: PASS, 18 runs.

Limit: learned mornings share learning history; twenty independent mornings were not
supplied. City positions cover only the site; distant geometric safety is UNKNOWN.
The lost pre-morning learning memories prevent exact reproduction of rerouting costs.
The brief’s claim of freed green does not hold for the supplied permissive program.
All alternative programs are assumptions, including clearance adequacy on the street.

VERIFIED (evidence/isolation.json): 207 one-car path trials at three seeds;
all entered and finished, with no lift, collision or 300-second stop. Every surviving
local route and start lane was tested under each distinct program. Busy service remains UNKNOWN.

VERIFIED (evidence/restore.json): all 5 city and local maps were recreated
with their original file fingerprints; unrelated map bytes stayed identical.

VERIFIED resource handling (evidence/resource_stop.json): a preflight stopped at
3930 MB before a simulation began; the same N ban case later started with 4679 MB.
Subsequent cases used fresh Python processes. The 4000 MB threshold stayed unchanged.

VERIFIED review limits: the cut-out demand runs used PERMISSIVE only. Clearance checks
checked lamp transitions and listed yellow times, not physical clearance adequacy.
Neighbour loads are assigned route visits; observed neighbour throughput was not retained.
The compute admission excludes unrecorded preparation time. Raw city outputs were deleted;
this review checks summaries and reruns code tests, not the twelve city experiments.
