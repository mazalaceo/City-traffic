# Rules written before the tests

ASSUMED pass rules for software verification, not limits for city maps:

* On a made-up 100 m road, three cars creep at 0.05 m/s; two depart at 0 s
  at positions 46 and 26 m, and one at 30 s. End at 301 s, step 1 s.
  Exactly two cars must have 300 consecutive seconds below 0.1 m/s.
  Expect the answer to remain two with 1, 2 and 5 road pieces. The rear
  car must count even though it is not first. All runs are SOFTWARE TESTS.
* Compare minimal FCD (per-step vehicle id and speed) with default FCD
  on the same made-up runs. Require the same answer and fewer bytes.
  Accumulated trip waiting cannot distinguish one long wait from short
  waits with the same total; lane summaries cannot identify rear cars.
* Use a two-level paired bootstrap: draw mornings, then seeds within each
  selected morning. Also show the ordinary paired-run bootstrap width.
  Expect wider ranges with strong shared morning effects; do not require
  that ordering for every possible dataset.
* A 90% bootstrap range is approximate. Protect decisions with a paired
  morning-level sign-randomization test at one-sided 1.25% per measure
  (four measures share an overall 5% false-BROKEN allowance), assuming independent
  mornings and symmetric differences at the tested ratio. Check a fixed
  synthetic equal-map population with repeated experiments. Require its
  BROKEN frequency <= 5% plus a predeclared three-binomial-standard-error
  allowance. Do not claim distribution-free bootstrap coverage.
* Missing/empty data, unmatched departures, duplicate keys, changed rules,
  incomplete per-step output and non-finite inputs must fail visibly.
* A lifted or unfinished car has unknown full delay: its delay upper bound
  is infinite. A map cannot earn MET on delay by losing these cars.
* Power study: use finished count tables as empirical variation only; never
  re-judge their experiments. Simulate true ratios 0.5, 1, 1.25, 2 with
  5, 10, 15, 30, 60 runs (respectively 5x1, 5x2, 5x3, 10x3, 20x3
  morning-by-seed designs). Expect few independent mornings to
  limit decisions. Report all owner-limit-dependent answers as curves if
  no owner limits exist. Do not invent a pass ratio.

ASSUMED execution: one SUMO/netconvert or numerical study at a time, one
thread, each subprocess timeout <= 1,200 s. Only tiny made-up SUMO runs;
no city runs are needed. Save small evidence, hashes and exact commands.

VERIFIED revision before the power study: use balanced seed counts.
VERIFIED tiny-test correction: the first 320 s test triggered SUMO default
lifts after 300 s. End at 301 s, before those lifts, and move initial
positions by 1 m so both early cars cross a cut within the observation.
No teleport setting is changed. Require zero lifts in the corrected test.

ASSUMED before the planning study: use the same 1.25% per-measure decision
gate in planning and production. Five mornings cannot meet that gate even
with perfect agreement, since the smallest exact p value is 1/32.

VERIFIED boundary correction before final tiny proof: a sample at t=0
starts the clock at zero. Require a sample at t=300 (301 samples), matching
SUMO waitingTime=300 in this constant-speed example. End at 301 s.

## Review checks declared before rerunning simulations

ASSUMED review pass rules: rerun the six cut-road proofs in a fresh folder;
expect two qualifying cars and zero lifts in each. Also run one car that
finishes early on the invented road: expect one normal arrival, zero
unfinished cars, and zero stands; early completion must be accepted only
when all cars arrived and the log and trace agree. Reject a wrong FCD
header, invalid teleport records and an incomplete early run. Rerun every
pytest test and the original full planning study without changing limits,
random seeds, repeat counts or statistical checks. Expect deterministic
planning CSVs to agree with saved results. These are SOFTWARE TESTS.

## Finite window delay and example power study

ASSUMED before new comparisons: measure delay only through the fixed end,
not future trip completion. For each censored car use reported delay as
lower bound and end minus scheduled departure as upper bound. Expect a
small censored share with a large gain to pass, but censoring a worse map
must not create MET. Test a four-car case by hand. Preserve all input checks.
ASSUMED example study: chance_N_s42 variation, 300 repeats, 1,000 bootstrap
draws, seed 8041; ratios .5/1/1.25/2, example limits 1/1.25/1.5, designs
5x3, 10x1, 10x3, 15x1, 20x1, 20x3, 40x1. Compare per-measure alpha .0125
(default split) with .05 (unsplit). Expect more independent mornings to
help; extra seeds cannot overcome five mornings. Examples are not proposals.
