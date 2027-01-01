# Diagnosis plan, written before comparison runs

All outcomes are SOFTWARE TESTS. No map or demand will be changed.
Thresholds and interpretations below are ASSUMED / OUR CHOICE.

1. Recount all 45 supplied original/chance mornings (three families, five days,
   three seeds). Use the named junctions and also a separately labelled 450 m
   neighbourhood. Compare the partial totals only where their scope matches.
2. Bad means at least one lift at Chingelt; at least five lifts within 450 m
   at the other places. Good means zero lifts in that same area over the full
   supplied morning. Intermediate cases stay intermediate. Select three bad
   mornings on different family/day combinations, preferring early first lifts.
   Match good controls with the same family/day and another seed where possible;
   otherwise choose different days. If three good mornings do not exist within
   a family, report that instead of relabelling failures. Cross-family good
   mornings are controls with different demand, not proof about the same demand.
3. Replay complete original route files on unchanged v25p from time zero, using
   the seed, begin time, lift threshold and all behavioural options in each
   source header. Keep tripinfo/vehroute devices and measurement definitions
   when originally present. Redirect their output to small local-only output.
   Preserve the source end time; stop via TraCI after the required prefix.
   A replay passes only if every lift event (time, vehicle, lane and reason)
   before the stopping time equals the source log in order, city-wide, including
   an explicitly reported empty prefix. An empty prefix alone is weak evidence.
   A failed replay cannot support a causal claim.
4. Record only the junction group and two adjacent road pieces, at one-second
   intervals, from 420 seconds before its first lift to 20 seconds afterwards.
   For a good control use its paired bad window. Snapshot leaders, foes with
   both response flags, desired route, next light and neighbouring lanes for
   waiting cars. Follow dependency chains; a foe alone is not a proven blocker.
   The first *persistent* stop is a car that waits at least 20 seconds, with
   onset reconstructed from SUMO's waiting counter. Check the first lifted car
   separately: it need not be the car that started the jam. A stop predating the
   recording gives a left-censored onset (the start was not observed).
5. Count every route turn, per family/day, once per visit. Show demand against
   lane availability and green time. Use an optimistic assumed 1,800 vehicles/h
   per lane during priority green, separately showing permissive turns. This
   is a screening calculation, not a measured capacity. Check shared lanes as
   well as individual movements, and the physical storage of short connectors
   (5 m car + 2.5 m gap, ASSUMED). Departure-time bins are not arrival-time bins.

Cheap falsification tests and expectations, fixed before their execution:

| Place / possible cause | Test and pass rule for rejecting the cause | Expectation |
|---|---|---|
| Chingelt: the named turn has no usable path | Enumerate its lane connections and drive every represented turn alone in an unchanged-map short diagnostic. Reject missing-path cause if each exits on its requested edge within 120 s without a lift or collision. | Paths exist; obstruction needs other cars. |
| Chingelt: demand alone explains a fixed fault | Compare three bad and three zero-lift controls, desired turns, discharge and standing-car dependencies. Reject demand-only explanation if a sustained mutual wait occurs with downstream space and competing flow absent. | Priority interaction or path/lane geometry may matter; UNKNOWN until traced. |
| Sambuu: a stored car cannot fit between the lights | Compare connector lane lengths with car length and inspect complete internal paths. Reject literal no-storage cause if an entire car can wait on a normal connector lane. This does not reject total storage in internal lanes. | 0.2 m connectors fail the storage screen. |
| Sambuu: a turn is impossible even in isolation | Drive each represented turn through both lights on unchanged map, alone, up to 120 s after departure. Reject missing-path cause only if all finish without lift/collision. | Isolated movements finish; interaction causes the jam. |
| Zaluu: wrong lane can be corrected on the tiny road | Enumerate reachable outgoing lanes for each incoming lane and requested next turn; screen shortest connector against car length and isolated drive of complete multi-junction routes. Reject unavoidable-path cause if all represented paths finish alone. A successful isolation run cannot prove that changing lane in a queue is possible. | Some lane combinations are fragile; exact failure UNKNOWN. |
| All: average demand necessarily exceeds service | Compute optimistic priority-green lane bounds, plus shared-lane loads. Reject a claim of *necessary* overload if that bound is not exceeded. A bound exceeded supports overload under that stated bound only; it does not establish actual street capacity. | Some queues can start even below an optimistic bound. |

Isolation is explicitly an artificial diagnostic with one vehicle, not a
comparison of city performance or a demand repair. It changes no map, capacity,
driver, jam or impatience setting. No additional green or altered control is
tested. Baseline repetitions, static screens and isolation tests run sequentially.
Each SUMO process has one thread and is terminated only by its own 20 minute
watchdog. A failed or timed-out run stays a failure, with no relaxed check.

## Additional screen, before its calculation

After the first three replay validations, the Chingelt waiting car had no close
leader and its requested link reported a foe, while the vehicle foe list was
empty. That is insufficient to name an individual blocking car. Add a gap
screen for each unsignalised turn: sum distinct conflicting route movements
from the network response bits, without counting a turn twice for multiple
lanes. Use independent Poisson arrivals and critical/follow-up gaps of 4/2.5
and 5/3.2 seconds (all ASSUMED; neither is calibrated to this junction).
Expected result: sensitivity to gap assumptions, without establishing actual
capacity. Even an overload in this screen cannot prove overload in SUMO or on
the street, because arrival timing and multi-lane correlations are unknown.

The sandbox prevents local sockets. Record with the installed SUMO C++ library
instead of Python TraCI. The data, options, vehicle queries and city-wide exact
lift-sequence pass rule stay the same. Output-only destinations become local
files or the null device; the original output devices are retained.

Before extending the zero-event control prefixes: continue simulation without
recording extra lanes until just after the first source city-wide lift, when a
source lift exists. Expect the same lift time and full event tuple. Pass rule
remains exact equality of every earlier event. Keep the initial validation as
history. This strengthens repeatability evidence for good local controls; the
local window and the good/bad classification do not change.

Before any isolation run: repeat the same path-and-entry-lane suite with seeds
42, 7 and 1042, sequentially. Expect the isolated paths to finish on all three.
Keep every per-trial result and short trajectory, including failed trials.
Failure at 120 seconds is a timeout, not proof that the turn can never work.
The starting lane variants are an artificial screen; they are not known lane
choices of the original learned drivers.

## Sceptical review, before repeat simulations

ASSUMED expectation: all 168 isolation trials pass again and all 15 new replay
prefixes repeat the full source event sequences, including collision lifts.
Use separate review output folders and the same windows, routes, seeds and
behavioural options. Keep every original artifact. Compare new local trace
contents with the originals, not just aggregate lift counts. Any mismatch is
a failed reproduction to investigate, never grounds to loosen the pass rule.

Correction to the original overload rejection rule: demand below an optimistic
upper service bound does NOT reject actual overload. It merely fails to prove
overload by that screen. The demand-only explanation and actual capacity stay
unresolved unless the separate observed dependency test rejects them. No
assumption or numerical threshold is changed to improve a result.
