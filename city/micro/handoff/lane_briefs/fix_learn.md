# Lane "fix_learn": repair the audit's findings in the repeated-day learning
Folders you own: city/micro/learn/, plus city/micro/audit/test_learn.py and the learning rows in city/micro/audit/FINDINGS.md.
Repeated-day learning: each simulated morning, some drivers compare the route they took with routes they remember or could have taken, and a few switch.
The whole-city runs will start again from morning 1 after your repairs, so this is the moment to correct the measuring.
Findings: best_at_boundary, penalty_minutes, stop_rounding, one_slot, warm_clock, recent_street, all_classes. Read audit/README.md and FINDINGS.md first.
For each choose REPAIRED, REFUSES or LEFT (meanings as in the audit's status lines), with a table in REPORT.md. The audit can be wrong: judge it yourself.
Rules
- Test first: see the case fail for the stated reason, repair, see it pass. Add a healthy twin.
- best_at_boundary: "the best route" must be the best the driver could have had. Check your search against listing ALL routes on many small random maps with
  random time-dependent speeds (some where leaving later arrives earlier). Report how often and by how much the old search was wrong. If an exact search is
  too slow for the city, keep the fast one, measure its error on the real new map with a sample of drivers, and print that error in every report.
- penalty_minutes: a dislike of a road (preference seconds) is not driving time. Gaps, savings and the eligible share must be in real driving minutes;
  choices may still use the preference. Show both, clearly named.
- Never change the share of drivers who may switch, the 10 s threshold, the stopping rule's limits or the gate (mean of mornings 16-20).
- Results must stay repeatable: same input, same seed, same output, also after a restart in the middle. The existing exactness and restart tests must pass.
- An old saved state must not be continued by the repaired rules: make it stop with a clear message.
- Speed: one morning's own calculation for the city may not get more than 25 % slower. Measure with tests/profile_run.py on a small sample of
  /home/lane/data/v24 (that map has known wrong speed limits: use it for timing and exactness only, never for conclusions).
- Real-socket (TraCI) tests may not start in your sandbox: list them, the reviewer runs them.
Then write in learn/README.md, for a beginner, what each corrected number means and what it does NOT mean.
