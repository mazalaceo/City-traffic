# Automatic checks

These programs look at a SUMO road network, or at a finished simulation, and say what is wrong with it.
*SUMO* is the free traffic simulator we use. A *net file* is its road map.

## The checks
| File | Question it asks |
|---|---|
| `signals.py` | Do two traffic-light greens send cars into each other? Is a turn never green? No yellow? |
| `accounting.py` | Are any cars lost? scheduled = entered + waiting outside; entered = finished + still driving + removed |
| `overlaps.py` | Did two cars ever cover the same ground? (also sliding sideways, which SUMO mostly misses) |
| `gridlock.py` | Is there a ring of cars each waiting for the next, so nobody can ever move? |
| `service.py` | Is there a turn that cars need but (almost) none ever get through? |
| `stuck.py` | Is there a car at the front of a queue that never gets going? (also two cars needing each other's lane) |
| `choke.py` | Did a place let many cars through and later far fewer, although cars were waiting? |
| `shortlanes.py` | Map only: where must cars change lane on a very short road? (run by itself, no simulation) |

## Run them
    python3 run_checks.py --net NET --routes ROUTES --run-dir s42 --run-dir s43 --run-dir s44 --simulate

`--simulate` runs SUMO first and records everything into those folders. A *seed* (42, 43, 44 here, ASSUMED)
fixes the simulator's dice, so a run can be repeated. To compare with the unchanged version, add
`--control-dir` (three times) and `--control-net`.

If each seed has its own arrivals, give one `--routes` per `--run-dir`, in the same order
(`--routes r42.xml --run-dir s42 --routes r43.xml --run-dir s43 ...`). A single `--routes` is shared by all runs.

Answers: **PASS**, **FAIL**, or **INCONCLUSIVE** ("I cannot tell", which is not a pass). **INSPECT** means a
person must look. The program's exit code is 0, 1 or 2 in the same order. **ALERT** lines never decide.

Traffic lights only:

    python3 signals.py check NET
    python3 signals.py fix NET NEW_NET --tl LIGHT_ID      # writes a copy; only 'G' becomes 'g'

`G` means "go, you have priority"; `g` means "go, but give way". SUMO does not make a `G` car give way.
**Do not rely on SUMO to warn you.** In one of our test networks (T1) turns that had to give way carried
`G` and SUMO gave no warning at all. Run `signals.py` on every net with lights.

## The overlap check
Every car is drawn as a rectangle with its own type's length and width, at every recorded step, and compared
with its neighbours. SUMO's own collision list is read too. The answer says for each pair how **deep** the
overlap was (how far one car would have to be pushed to stop it), and splits the pairs into:
- **lane-change clip**: one of the two cars was changing lane within 3 s (ASSUMED);
- **other**: anything else, the more worrying kind;
- **seen by SUMO only**: in SUMO's list but not found on the recorded positions.

On one Central Post Office seed with 3 s sliding lane changes: 152 pairs (151 clips, 1 other, deepest 2.08 m)
where SUMO reported none. SUMO does report some such cases, so keep both sources.

**What time steps can miss.** A fast car can pass through another between two recorded moments. The check also
moves each pair in straight lines between steps; pairs found only that way are listed separately and give
INCONCLUSIVE, not FAIL, because those positions were never recorded. This cannot see: anything between steps
more than 1 s apart, a car's true path inside a curve, a car that SUMO moved a whole lane at once, or a car
in its first or last step. Touching by less than 5 cm is ignored (ASSUMED).

## The stuck-car check
A long queue that still moves is a **result**. A queue whose front never moves is a **fault** (FAIL).
A car "stands" while it has not moved on by 2 m. A **long** wait is 3 signal cycles and at least 300 s
(PROVISIONAL, ASSUMED numbers, like all in `stuck.py`). At the end of the run each long-standing car is followed
to the front of its queue. The report names the **first** such place: time, cars, the reason if it can be
known, and how many cars are queued behind.
- **lane-swap lock**: cars side by side, each needing the other's lane. The ring check (`gridlock.py`) cannot see it.
- **front never moves**: needs another lane / waits on a give-way / way out full / red / unknown.
- **ALERT, not a fault**: a long wait at the front that ended (for example many minutes on a give-way green), and
  cars stuck behind a front that does still move, very slowly.

Read the ALERT lines even on a PASS. It cannot judge cars that stopped less than one long wait before the run
ended. If the position file starts late, it says when the car came onto its road instead.

## Slow strangling
    python3 choke.py --net NET --routes ROUTES --run-dir s42

`stuck.py` sees queues that never move; `choke.py` sees queues that move far more slowly than before. It first
finds road entries and light approaches that lost flow (ALERT at 30 % fewer cars, FAIL level at 50 % fewer for
15 minutes; PROVISIONAL, ASSUMED). Then it follows the hold-up to its **bottleneck** (the last held-up road
before a free one) and judges the bottleneck's own flow:

| Answer | Means | Verdict |
|---|---|---|
| bottleneck lost flow | the bottleneck itself passes far fewer cars, with cars waiting | FAIL |
| spillback | the bottleneck works as before; the queue behind it just got long | ALERT |
| no way out | no free road ahead: a circle, or held up to where the cars' trips end | FAIL |
| unclear | the bottleneck could not be judged | INCONCLUSIVE |

(The last three rows are only ALERT when the loss was small.) No queue anywhere for 5 minutes: PASS, "no lasting
queues".

**The bottleneck step was added after seeing the first results.** A long road that is only filling up lets fewer
and fewer cars *in* while the light at its end works steadily, so judging the road entry alone called a healthy
overloaded road a fault. The same day the rule for very short roads was added (a 12 m piece cannot hold 2 waiting
cars per lane), because without it the walk stopped one piece before a give-way. The limits did not change.

`run_checks.py` runs it too. A run with queues but too short to compare them (under about 25 minutes) comes out
INCONCLUSIVE, so simulate longer than that.
Read a FAIL at a **give-way** with care: it also happens when the road it gives way to got busier. The report
then adds how many cars went through the merge altogether.
Falling demand does not count. It is fast when SUMO ran with `--vehroute-output.exit-times true`, else it reads
the position file. It cannot see a place that was choked from the start, or a good level that passed before any
queue had formed.

## Short roads (map only)
    python3 shortlanes.py NET --csv worst.csv

Lists short roads (under 15 m, ASSUMED) where the lane-to-lane connections force a lane change, ranked by changes
per metre, with coordinates. They are places to **look at**, not proven faults. U-turns are left out. It does not
see a car that must pick its lane early because the next road is very short; `stuck.py` does.

## What a run folder must hold
`runfiles.sumo_options()` gives the SUMO options that write all of it. If something is missing, the check that
needs it says INCONCLUSIVE. If you start SUMO yourself, the positions need
`--fcd-output.attributes x,y,angle,speed,pos,lane` (every second or more often), and the trip and route outputs
need `write-unfinished true`.

## Limits (read before trusting a PASS)
- A PASS means "these checks found nothing", not "the junction is right". Nothing here was compared with a street.
- Overlaps are judged from recorded positions, on a flat map: a bridge over a road would look like an overlap.
  Cars are rectangles; see "What time steps can miss".
- Rings: a car waiting to change lane beside a car in another lane is not linked to it. Every car counts as 5 m
  long (ASSUMED). A broken-down car is treated like a queued one.
- Blocked turns: the rule and its numbers are a PROVISIONAL draft. It needs three seeds and teleporting off.
  No turn has been confirmed legal on the street. A turn that never builds a queue comes out INCONCLUSIVE,
  so a busy junction with free right turns will rarely get a plain PASS. A very long green counts as one green,
  which makes the floor very low.
- Made for one junction or a corridor, not the whole city (the position file would be huge).

## Cost
Measured on a busy shared machine. On two jammed runs (600 m around a junction, one hour, 1 s steps, about
1.8 million car positions) all checks together take 20-25 s; the stuck check is about 5 s of that. The position
file is read once and kept in memory for the other checks if it is under 80 MB packed (about 0.7 GB of memory
for a 38 MB file). The locked corridor run (219 MB file, not kept) takes about 1.5 minutes before the stuck check.

## Tests
    python3 -m pytest -q tests
They build tiny road networks and run SUMO, in under a minute.
