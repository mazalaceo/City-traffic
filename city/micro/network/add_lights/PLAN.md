# Rules fixed before simulation

ASSUMED experiment rules, 1 January 2027. SOFTWARE TESTS only; no simulation
has passed an exam. No delay or throughput result selects a place or timing.

REPORTED sources: ../reported_lights/evidence/audit.csv and
../../evidence/reported_lights.txt (2022–2025; current operation UNKNOWN).
MAPPED places: all nodes on the named street within 250 m of each supplied
landmark. List even two-arm continuations, minor accesses and divided-road
parts. Distances are projected metres. Examine road names, classes and
geometry, not traffic. Prepare every plausible alternative. R28/R40 cannot
enter the handover unless only one plausible crossing remains. R43 uses the
inferred crossing in ../reported_lights/PLAN.md and ../../DECISIONS.md.

VERIFIED base recipe: ../junction_repair/provisional_v25p.json with
apply_v25p.py. Compare unpacked SHA-256 to the brief's required v25x hash.
Do not silently add split_crossings joins: the required hash is explicitly
published for drawing repairs 8 and 10 alone in RESULTS_v25p.md. If it does
not match, use v25p only and disclose the failure.

ASSUMED single timing rule for every place and both bases:
- Use the nearest mapped controller's sum of nominal phase durations as cycle.
  Offset zero. Real timing everywhere remains UNKNOWN.
- Group opposite approaches geometrically (within 30 degrees of opposite).
  Other approaches get separate stages. Preserve existing conflict/yield
  tables. Split a group further if those tables cannot support it safely.
- Rule case: left turns give way when the existing request table requires it,
  as in the other mapped lights. Never invent a yielding relationship.
  Priority conflicts without a yielding relationship require separate stages.
- Alternative: the same construction with left/U turns in their own stages.
- Each stage's weight is the number of distinct incoming lanes it serves.
  Divide remaining green seconds in those proportions; use integer seconds
  with largest remainders and at least one second per stage. Resolve ties by
  stage order. Never use demand counts. Fail if the nominal cycle cannot fit.
- Yellow is max(4, ceil(1 + approach_speed / (2*3))) seconds: 1 s reaction and
  3 m/s² deceleration are ASSUMED. The referenced patch.py actually fixes
  yellow at 4 s; retain that floor and disclose this difference from TASK.
  Clearing is ceil(max((internal path length + 5 m)/minimum path speed))+1,
  as in that file. For divided crossings include connecting road lengths.
  If an internal red gate can trap a car, reject the text-only construction;
  do not change a road, turn, request table or waiting spot to make it pass.

Gates: strict text-only patch, unchanged source bytes outside junction type,
connection signal references and added tlLogic. Every movement gets green;
no incompatible priority greens or yielding conflicts without existing rules;
yellow and computed clearing between greens. Load without new warnings.
One isolated car on every lane path must enter, finish, and avoid collisions,
lifts and waits >=300 s. Test actual phase clocks at a one-second step.
A failed construction stays rejected, not tuned using demand outcomes.

ASSUMED cut-out matrix: each plausible place alone, cases none/rule/alternative,
four families N_s42/N_s7/D_s42/D_s7, learned day 20, five seeds (the source
seed plus 0,1,2,3,4). The brief does not specify which learned day for local
runs; fixing day 20 uses the same morning as its city check and varies only
SUMO randomness. These are five seeds, not five independent mornings.
Keep every contiguous learned visit, including one-edge visits and repeated
entries. Boundary arrival comes from recorded previous-edge exit time;
original starts retain scheduled attributes. Unreached boundaries are counted
and remain unknown, never rescheduled by guesswork. Retain outer roads far
enough outside (at least 600 m junction radius plus incident edges); list
short entrances explicitly, never repair them by changing map capacity.
Same schedules and options in each matched triple. Use source additional
measurements only with their output redirected; remove no demand or behaviour.
For diagnostic observation preserve the source lift setting, never use it to
repair a fault. Isolated tests turn lifts off. Count each diagnostic lift.

REJECT for faults only: new collision/rectangle overlap movement pairs absent
in the matched no-light cut-out, or a demanded movement with queued cars
and zero discharge while its baseline has discharge. An isolated movement
that cannot discharge also fails. More delay, queues, unfinished cars or
>=300 s stops alone do NOT reject. Record them openly, by approach.
Do not call missing measurements a pass. Overlaps use existing checks' 5 cm
rectangle tolerance; distinguish lane-change clips and swept estimates.

Only lights passing structural, isolated and every required local comparison
may be admitted. If none are admitted, perform zero city runs. Otherwise at
most eight city runs: day 20, four families, source seed, none vs all admitted
rule lights on the verified base, original 30% schedules unchanged. These
four pairs only check for breakage and cannot establish better or worse.
No full-demand or model acceptance claim.

ASSUMED expectation: lights can prevent give-way starvation and can increase
queues and delay. Permissive lefts may expose waiting-spot faults; protected
stages may leave less green. Some locations may remain ambiguous. The sign
of any delay change is UNKNOWN. Rejections and null results are retained.

One process and one thread per run, <=1190 wall seconds, free -m >=4000 MB
before each run (wait and retry otherwise). The separately authorised ongoing
comparison may continue; never stop another owner's process. Save each run
atomically immediately, fingerprint inputs/code, and resume only exact matches.
Generated work <400 MB; evidence <2 MB. Unit tests use small kept maps and
no private data, no simulation, no memory or idle-process gate.

ASSUMED observation detail, fixed before the first simulation: in every local
matched case enable collision.check-junctions=true and collision.action=warn
and write collisions, including shapes outside the target crossing. This makes
faults observable without using collision removal as a repair. Source 300 s
waiting lifts remain diagnostic and unchanged between cases. The existing
rectangle Finder also checks every one-second sample and interpolated sweeps;
lane-change clips and swept-only estimates are reported separately. New
recorded non-clip movement-pair overlaps reject; clips and swept-only events
remain explicit diagnostics because their physical interpretation is uncertain.
