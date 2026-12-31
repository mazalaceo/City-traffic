# Lane "fix_gates": repair the audit's findings in the map gates, junction load and video measuring
Folders you own: city/micro/network/working_v2/, city/micro/network/junction_load/, city/micro/observe/measure/, plus city/micro/audit/test_working.py, test_junction.py, test_observe.py, and your rows in FINDINGS.md.
Background: city/micro/audit/ holds an audit of our measuring code. FINDINGS.md has one row per problem and test_*.py shows each with a small case marked
`@bug` (a known problem). Read its README.md and FINDINGS.md first. The audit can be wrong: judge each row yourself.
For every row in your part choose ONE and write it in a table in REPORT.md:
  REPAIRED      the code now gives the hand-calculated answer. Remove the `@bug` mark so the test is an ordinary passing one.
  REFUSES       input is missing or inconsistent, so the check now says INCONCLUSIVE or stops with a clear message instead of PASS.
  LEFT          the finding is wrong, only a definition, or cannot happen with files we make. Give the evidence and keep the mark.
Rules
- Test first: see the case fail for the stated reason, then repair, then see it pass. Add a healthy twin where a repair could cause a false alarm.
- Never change a pass limit, margin or time limit. A verdict on complete, healthy data may only change if the old one was miscounted: name each such change.
- A repair that makes real, complete SUMO output INCONCLUSIVE is a new fault. Check with real output from small runs you make yourself.
- Small, plain changes. Do not restructure files. Do not touch folders outside your part (city/micro/learn/ belongs to someone else).
- Keep output keys and command options that other code reads (grep for users before renaming). Update the folder's README where behaviour changes.
- All existing tests of your folders must still pass. TraCI and browser tests may be unable to start in your sandbox: list them, the reviewer reruns them.
- In REPORT.md list every published number (READMEs, city/micro/handoff/CHECKPOINT.md) that your repairs could change, so the reviewer can recount it.
- At the end update the status line and the rows in FINDINGS.md for your part only.
Order: control.py and loadtest.py first (the new-map gate), then gates.py, junction_load/study.py, observe/measure.
repeat_lift: the written rule says "cars". Compare distinct cars, keep the number of lift events beside it. Do not change the 1.25 margin.
junction_load: do not recompute the published city tables (the input is not in your copy). Say which could change and give the exact command to redo them.
