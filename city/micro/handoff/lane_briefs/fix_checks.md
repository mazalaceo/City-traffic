# Lane "fix_checks": repair the audit's findings in the checks
Folders you own: city/micro/checks/, plus city/micro/audit/test_checks.py, the waiting_records case in audit/test_learn.py, and your rows in FINDINGS.md.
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
Order: first the ones that can hide a fault (three_turns, invisible_ring, invisible_queue, outside_only, unknown_demand, changed_ring, short_recording,
future_replaces_missing, missing_program, missing_collision_settings, seed_checks, equal_flow_alert), then the rest.
A jam whose cars slowly change is still a jam: if changed_ring is repaired, the "ring" fault must still catch a standing jam where single cars are replaced
at the back. Keep the age of the same blocking circle and the age of the jammed place as two separate numbers, and say which one decides.
