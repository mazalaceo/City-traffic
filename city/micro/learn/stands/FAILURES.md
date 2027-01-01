# Construction failures, retained plainly

VERIFIED (commands during this work): these failures were fixed before the
final comparisons. They are software and fixture failures, not traffic findings.

- The first tiny invocation tried `/usr/bin/time`, which is not installed:
  `FileNotFoundError: [Errno 2] No such file or directory: '/usr/bin/time'`.
  The runner now obtains the child's memory with the operating system's wait4.
- The first warning comparison compared printed decimal strings:
  `AssertionError: lift events differ`. Times were equal, but precision changed
  their spelling. The comparison now preserves vehicle, lane and cause text
  and compares the parsed event time exactly.
- The second tiny fixture lacked an active qualifying stand at cutoff:
  `AssertionError` on the `end of window` coverage assertion. A held car was
  added; this did not change the counter's definition or threshold.
- One tiny invocation supplied `--precision` twice:
  `Error: A value for the option 'precision' was already set.` The normal
  command now receives it once, and the pipe replaces an existing value.
- The first pure unit-test invocation used a temporary directory whose parent
  was absent: `2 passed, 2 deselected, 5 errors in 0.19s`. Creating the owned
  temporary parent fixed it: `7 passed, 2 deselected in 0.11s`.

VERIFIED: obsolete generated tiny trials were removed to save space; their
failures remain recorded here. The final tiny evidence is in `evidence_final`.

VERIFIED city checker failure: new runs matched one another, but source
comparison stopped at `trip differs: v11836 timeLoss 12.39 12.385`.
Python round-to-even is wrong for SUMO's millisecond timeLoss strings.
Across all 26,352 source cars, ordinary rounding gave 1,345 discrepancies;
using decimal half-up for every field left 12 speedFactor discrepancies.
TimeLoss half-up plus ordinary binary-float formatting for float attributes
left exactly zero discrepancies. The final checker applies these distinct
printing rules, and still requires exact departure/arrival/duration/outside/
waiting/stop times. New runs all use precision 17 and compare exactly to
one another. A regression test rejects a one-millisecond change that rounds
to the wrong source timeLoss. No simulation setting or count rule changed.

VERIFIED first full-suite result: `1 failed, 15 passed in 3.08s`.
The exact-0.1 test correctly found zero stand cars but wrongly expected zero
lifts. A normal executable control also lifted that car once; full precision
FCD confirms at least 301 samples all at exactly 0.1 m/s, and all trip fields
match libsumo. The test now requires that positive lift count and exact control
agreement. This proves another threshold difference from SUMO's own waiting
logic, rather than removing the counter's strict threshold check.
