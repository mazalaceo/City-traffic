# Comparing maps: SOFTWARE TESTS

**First real use, 2 January 2027: corrected map ACCEPTED** ([comparison_1/RESULT.md](comparison_1/RESULT.md)).

## Frozen Method 1

VERIFIED (self-review regressions): the reader rejects negative entered-car delay
components and standing-count files absent from the morning receipt. The full
requirement audit and remaining scope limits are in `SELF_REVIEW.md`.

ASSUMED: `METHOD_1.md` stays frozen. `method1.py` is the separate judge for
that method; the older commands and old verdicts below retain their meaning.
Start from the repository root with the command in
[`../learn/sequences/README.md`](../learn/sequences/README.md).
After all 20 pairs are terminal, judge once with:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/compare/method1.py city/micro/learn/sequences/work
```

ASSUMED: a sequence seed, rather than a morning, is one independent observation.
The outer bootstrap draws whole sequences, the inner draw selects three
matched mornings inside each selected sequence. A bootstrap means drawing
the observations again with replacement to estimate how much the answer varies.
The sign check reverses whole-sequence differences, never individual mornings.
The fixed 4,000 draws, 1.25 limit and 1.25 percent sign allowance cannot be set
on the command line. Main delay decides acceptance; secondary counts can only
reject. Reference zero events mean that secondary measure is not judged.

ASSUMED: reports contain morning and sequence absolute counts and shares of
scheduled cars, with equal weights within and across sequences. Overall
counts in `overall` mean cars/events per morning; `totals` also gives their
absolute sum across car-mornings. Shared IDs on different mornings count again.
Delay has lower and upper bounds over every scheduled car. Trip time and
distance include unfinished cars' observed progress and are lower bounds
when any car is censored. Standing-car counts stay unknown unless a receipt
contains `standing.json`, a list of distinct scheduled car IDs. The current
pipe recorder is described in sequences/README.md. No count is inferred from lifts.

ASSUMED original predeclared synthetic proof (expanded below): use 300 experiments for each of the
N_s42 and N_s7 noise populations, true ratios 0.8 and 1.0, 20 sequences and
three measured mornings each, 4,000 draws. Pass if false FAILED for equal
maps is at most 0.05 plus three binomial standard errors: 0.08775.
Expectation: delay often accepts both ratios; noisy secondary events rarely
reject equal maps. The model preserves consecutive empirical mornings
(cyclic wrap is an assumption), shares sequence starts between maps and
draws their seed responses independently. It cannot establish real-world
power or errors in demand. Exact settings and results go in
`method1_power.json`; run `python3 city/micro/compare/method1_power.py
city/micro/compare/method1_power.json` with the same one-thread environment.

ASSUMED original real smoke proof: seed 101, both maps, 30 percent of all 87,841
scheduled trips, one morning each. Require unchanged matched IDs, departures
and translated ends, every car in tripinfo, simulator end 5399, saved memory
and retained evidence under 20 MB per arm. Expect both mornings to finish
within 20 minutes and need roughly 2 GB each; memory and time are measured.
This checks execution only; no map verdict or ratio is drawn. Delete only
this newly created proof folder after recording its measurements. The real
20-pair comparison must start in a fresh empty folder.

## In plain words
You have an old map and a new one and want to know: does traffic jam more on the new one? Simulated mornings differ a lot by chance, so one morning on each map proves nothing.
This tool compares many mornings with the same cars, and answers one of three things:
- **MET**: the new map stays inside the limit, and chance is an unlikely explanation.
- **BROKEN**: it is over the limit, and chance is an unlikely explanation.
- **CANNOT TELL**: the mornings differ too much. This is an honest answer, not an error.

You set the limits BEFORE the runs. The tool stores a fingerprint of them (a checksum) and refuses to work if they change later.

It looks at four things: cars lifted (picked up by the simulator after standing 300 s), cars that stood 300 s anywhere, delay per car, and cars that did not finish.

**What we learned about planning.** Different mornings count, repeats of the same morning help less: with five mornings there is never an answer, however often each is repeated. The number of lifted
cars is so noisy that even two EQUAL maps mostly give CANNOT TELL with a limit of 1.25: with 20 mornings of 3 seeds each, 24 % MET and 76 % CANNOT TELL.

**How noisy are the others?** (`noise_runs.csv`: 90 finished mornings; `noise_plan.csv`; 1 January 2027; SOFTWARE TEST, no simulation has taken an exam.) Spread between mornings as a share of the mean,
over six groups of 15 mornings: lifted cars 0.8-1.9, cars that do not finish 0.5-1.9, **delay per car 0.05-0.18**. Two EQUAL maps, example limit 1.25, chance of the answer MET (N_s42 / N_s7):

| mornings x repeats | delay per car | not finished | lifted |
|---|---|---|---|
| 7 x 1 | 40 % / 44 % | 17 % / 22 % | 14 % / 8 % |
| 10 x 1 | 54 % / 64 % | 14 % / 24 % | 5 % / 8 % |
| 10 x 3 | 78 % / 96 % | 6 % / 34 % | 10 % / 17 % |
| 20 x 1 | 83 % / 94 % | 9 % / 18 % | 14 % / 11 % |

So delay can decide, the counts of lifted and unfinished cars almost never can, and a rule that needs MET on all four will practically never accept a map, even one just as good. Delay does not hide
these cars: for MET each lifted or unfinished car of the new map is counted with all the time it could have lost. A limit of 1.1 for delay is too strict for 20 mornings (4-10 %), because those bounds
alone differ by 8 %. ASSUMED: mornings independent, both maps equally noisy, 200 tries per number (error up to 4 points). Cars standing 300 s: still not measured. Limits are for owner and adviser.

The rest of this page is the exact description.

ASSUMED scope: these are simulator comparisons, not traffic measurements.
No simulation here has passed an exam. Rules and expectations are in PLAN.md.

## Measures and finite delay bounds

ASSUMED definitions over the same observation window on both maps:

| Measure | Definition and treatment of missing or lifted cars |
|---|---|
| lifts | SUMO teleport events; repeated lifts count repeatedly. An unfinished car without a lift contributes zero, so use all four measures together. |
| stand300 | Unique cars observed below 0.1 m/s continuously for at least 300 s anywhere; a counted stand survives arrival/lifting, but off-road time is excluded and a teleport resets continuity. |
| delay | Mean within-window delay bounds over every scheduled car, using the rule below. No finished-only subset enters a decision. |
| not_finished | All scheduled cars without a normal arrival by cutoff, including never-entered and removed cars; never-entered is also reported separately. |

ASSUMED delay rule: lower delay is SUMO timeLoss + departDelay, or elapsed
outside waiting for a never-entered car. Normal, never-lifted finished cars
have equal lower and upper values. For lifted, removed, unfinished or
never-entered cars, upper delay is cutoff minus scheduled departure.
Average the lower and upper values over ALL scheduled cars.

ASSUMED justification: within this fixed window, a car cannot lose more
than every second available since its scheduled departure. Departure
waiting and time lost while driving occupy that same elapsed time;
nonnegative ideal travel time cannot increase the maximum. Teleporting
cannot create extra clock time. This upper bound cannot be too small for
within-window delay. It says nothing about delay after the cutoff. Inputs
whose reported lower delay exceeds that elapsed window are rejected.
Never-entered cars have equal bounds: their entire available time was spent
waiting outside. SUMO timeLoss uses each car's desired driving speed, so
route/driver definitions still need review when maps change.

ASSUMED decision for delay: for MET use candidate UPPER / control LOWER;
for BROKEN use candidate LOWER / control UPPER. Both matched analyses,
90% ranges, ratios and answers are reported as `for_met` and `for_broken`.
`ratio_bounds` and `range90` enclose both comparisons. The same bootstrap
indices are used for the two bounds. A few lifted cars need not prevent
MET, but lifting many cars cannot manufacture a gain from reported zeroes.
VERIFIED (tests): one lifted car among 1,000 with a large gain can pass;
censoring a worse map does not produce MET; a four-car fixture gives
lower/upper means 40/77.5 seconds by hand.

## Exact stand recording

ASSUMED stand definition: intentional stops and creeping below 0.1 m/s
count; exactly 0.1 breaks continuity. First slow sample starts the clock at
zero: t=0 through t=300 spans 300 s (301 samples at step 1). Road/lane IDs
never reset the clock. Exactness refers to this per-step observed span,
not unobserved between-step motion or SUMO's internal waiting-time counter.

VERIFIED (retained six made-up SUMO runs in evidence/tiny): two early cars
creep at 0.05 m/s, a third departs 30 s later, end=301 and step=1. Exactly
two qualify with 1, 2 and 5 road pieces. Full traces check rear-car position
and crossing cuts. Minimal and full traces agree; no proof run has lifts.

VERIFIED (help/schema and proof): cheapest tested built-in field selection
is gzipped FCD (floating car data) with ID and speed each step. Cumulative
waiting cannot distinguish one long wait from separate short waits; lane
summaries lose rear-car identities. A global storage/CPU optimum and city
recording cost remain unknown. Use these recording options alongside the
agreed simulator options, preserving all traffic assumptions:

```
--fcd-output OUTPUT/fcd.xml.gz --fcd-output.attributes id,speed --precision 17
--tripinfo-output OUTPUT/tripinfo.xml
--tripinfo-output.write-unfinished true --tripinfo-output.write-undeparted true
--begin BEGIN --end END --step-length STEP --seed SEED --threads 1
--log OUTPUT/sumo.log
```

ASSUMED usage: record every car every step across the window. Precision 17
avoids rounding speeds across the threshold. The streaming reader checks
all steps and cars, both configuration headers, and known teleport gaps.
No teleport, jam, impatience or capacity option is a repair.

## Freeze owner rules and match runs

ASSUMED usage from the repository root:

```
python3 city/micro/compare/tool.py freeze RULES.json SCHEDULE.json LOCK.json
# Record the scheduled runs sequentially, then:
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/compare/tool.py compare LOCK.json RESULT.json
```

ASSUMED rules: fill every null in limits.example.json. Limits are maximum
candidate/control ratios, with smaller better; the owner chooses them
before runs. Supply begin/end/step too. No operative limits are shipped.
Schedule rows have morning, integer seed, and control/candidate objects,
each with routes and output paths. Example shape:

```json
[{"morning":"01","seed":42,
  "control":{"routes":"work/control.xml","output":"work/control01"},
  "candidate":{"routes":"work/candidate.xml","output":"work/candidate01"}}]
```

VERIFIED (tests): freeze requires absent unique output folders, explicit
vehicles, balanced seed counts per morning, matching cars/departures/type
settings, valid integer seeds and an observation window covering demand.
The result includes the rules checksum (SHA-256 file identity), lock checksum
and output checksums; changed rules/routes and older output are rejected.
Paths are relative to the repository. Outputs are not overwritten. These
workflow checks do not protect against deliberate rewriting of all files;
additional simulator inputs and route translations remain for review.

## Ratios, ranges, and the split allowance

ASSUMED method: divide candidate totals by control totals. Bootstrap means
drawing observed data again with replacement: draw whole mornings, then
matched seeds inside each selected morning. Report 5th/95th percentiles
as an approximate 90% range, plus ordinary independent-run bootstrap range
and their width ratio. Defaults: 4,000 draws, seed 1. Zero control events
in a morning force CANNOT TELL; 0/0 is undefined, not an improvement.

ASSUMED decision: MET needs the whole relevant range at/below the limit;
BROKEN needs it above. Both require a morning sign-randomization check:
reverse morning differences at random and count equally extreme totals.
It assumes independent mornings and symmetric differences at the tested
ratio. Use all signs up to 12 mornings, otherwise 1,999 signs plus the
observation, seed 2. Default per-measure allowance is 1.25%; adding the four
allowances bounds false BROKEN for any measure by 5% under those assumptions.
Overall MET requires all four MET; overall BROKEN needs one BROKEN.

ASSUMED choice shown for comparison: unsplit 5% PER measure can be more
decisive but its four-measure false-BROKEN bound is up to 20%, not 5%.
Default stays split. To choose unsplit before runs, put
`"split_allowance": false` in the owner rules file; it is frozen and checksummed
alongside limits. Omission or true keeps the default. The result reports
`per_measure_alpha`. This choice does not change the 90% displayed range.
Five mornings' smallest sign probability is 1/32,
above 1.25%, so five mornings can never decide here, however many seeds.
VERIFIED (equal-map tests): single-measure BROKEN 6/600; any of four 22/600.
The predeclared acceptance bound remains 5% plus three binomial standard
errors (7.67%). These are synthetic checks, not city error guarantees.

## Beginner planning examples (examples, NOT proposals)

ASSUMED model declared before running: use chance_N_s42 lift variation,
same sampled morning on both synthetic arms with independent seed responses.
Scale candidate to population-mean ratio 0.5, 1, 1.25 or 2. Assume future
mornings independent draws from the five observed mornings. Each case uses
300 experiments, 1,000 bootstrap draws, seed 8041; drawing seeds vary.
These finite-draw probabilities need not equal the 4,000-draw default exactly.

VERIFIED (examples.py, evidence/examples.csv): cells are rounded percent
MET / BROKEN / CANNOT TELL with the DEFAULT split. CSV has exact frequencies
for both split and unsplit checks on the same draws. Sampling standard
error is at most 2.89 percentage points, apart from model/drawing uncertainty.
The three limits below are illustrations, never owner proposals.

| True ratio | Example limit | 5×3 | 10×1 | 10×3 | 15×1 | 20×1 | 20×3 | 40×1 |
|---:|---:|---|---|---|---|---|---|---|
| 0.5 | 1 | 0/0/100 | 30/0/70 | 65/0/35 | 45/0/55 | 52/0/48 | 93/0/7 | 81/0/19 |
| 0.5 | 1.25 | 0/0/100 | 40/0/60 | 83/0/17 | 63/0/37 | 70/0/30 | 99/0/1 | 97/0/3 |
| 0.5 | 1.5 | 0/0/100 | 49/0/51 | 90/0/10 | 77/0/23 | 86/0/14 | 100/0/0 | 100/0/0 |
| 1 | 1 | 0/0/100 | 0/0/100 | 1/2/98 | 1/1/98 | 1/2/97 | 1/1/98 | 0/1/99 |
| 1 | 1.25 | 0/0/100 | 7/0/93 | 11/0/89 | 7/0/93 | 7/0/93 | 24/0/76 | 11/0/89 |
| 1 | 1.5 | 0/0/100 | 11/0/89 | 35/0/65 | 16/0/84 | 17/0/83 | 60/0/40 | 39/0/61 |
| 1.25 | 1 | 0/0/100 | 0/10/90 | 0/13/87 | 0/7/93 | 0/7/93 | 0/16/84 | 0/13/87 |
| 1.25 | 1.25 | 0/0/100 | 0/2/98 | 2/1/97 | 1/2/97 | 2/0/97 | 1/1/98 | 2/2/96 |
| 1.25 | 1.5 | 0/0/100 | 10/0/90 | 9/0/91 | 7/0/93 | 7/0/93 | 15/0/85 | 8/0/91 |
| 2 | 1 | 0/0/100 | 0/31/69 | 0/65/35 | 0/36/64 | 0/54/46 | 0/92/8 | 0/84/16 |
| 2 | 1.25 | 0/0/100 | 0/17/83 | 0/43/57 | 0/23/77 | 0/28/72 | 0/70/30 | 0/53/47 |
| 2 | 1.5 | 0/0/100 | 0/10/90 | 0/21/79 | 0/11/89 | 0/16/84 | 0/31/69 | 0/25/75 |

VERIFIED (same study): with true ratio .5 and example limit 1, 5×3 has
MET 0% split versus 57.7% unsplit; 10×1 has 30% versus 47.3%; 20×3 has
93.3% versus 97.3%. Across the 84 example cases, splitting adds 0–76
percentage points of CANNOT TELL. The CSV lets the owner examine each cost.

ASSUMED interpretation: more independent mornings unlock decisions and
usually help. More seeds can reduce within-morning noise (10×1 to 10×3),
but cannot replace independent mornings. With 15 runs, 5×3 cannot decide,
while 15×1 sometimes can. There is no universal required run count.
NOT COVERED: mornings of ONE learning run follow each other; they are not
independent draws. Their serial dependence, unseen extremes, different map
responses, stand/delay power and real traffic validity are not established.

VERIFIED retained older study: evidence/planning contains compressed CSVs
and settings for the original nine populations, four ratios and five run
counts, including matched_N_s42 variation. Duplicate repeats were removed.
Seven distinct real SUMO cases remain; duplicate proof cases were removed
from test parametrization, not replaced by invented runs. Full proof
networks are kept once per layout. Generated node/edge input copies and
minimal-case network copies are omitted; tiny.py rebuilds them in a fresh
folder. Saved command files remain the original exact invocation records.

## Reproduce

```
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 city/micro/compare/tiny.py FRESH_FOLDER
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 timeout 1200 python3 city/micro/compare/examples.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q -s city/micro/compare
```

VERIFIED file guide: measures.py reads SUMO; inference.py resamples and
compares bounds; tool.py freezes and evaluates; study.py implements the
original model; examples.py makes the beginner table; test files cover
inputs, inference, finite bounds and retained real output. Geometry is
ASSUMED; no street evidence is introduced. Git commits belong to the runner.

## Chief engineer runner revision

ASSUMED updated operational limits are authorized in the current brief: up to
three simulations concurrently, three hours per morning, 1.2 GB per result folder.
The fixed statistical METHOD_1.md is unchanged. See sequences/README.md for the
single start command, external data/copy paths and reference-run import.

ASSUMED expanded power predeclaration: same 300 trials, 4,000 bootstrap draws,
seed 91031 and empirical model; true ratios 0.8, 1, 1.10, 1.25 and 1.40.
At 1.25 the ACCEPTED share must be <= 0.087749 (5% plus three sampling errors).
Expect few accepts at the boundary and more failures at 1.40. Report any failure
of this rule, without changing limits, seeds, trial counts or the method.

ASSUMED current city smoke rule: seed 101, full
30-percent paired sample, one morning per map, --jobs 2 from a fixed repository
copy with external data/results. Both engines must overlap; receipts, car
accounting, file locks and <20 MB retained per arm must pass. Expect completion
inside the chief's three-hour limit. No traffic outcome is a pass condition.

VERIFIED (chief_power_fast.json): boundary acceptance 0/300 for each population;
equal maps never FAILED. At 1.40 only 52/300 and 80/300 FAILED; the remaining
trials were INCONCLUSIVE. This is weak rejection power, not a validated traffic
test. The study caches the exact production resampling indices as multiplicity
weights (how often each morning was drawn); production inference is unchanged.
