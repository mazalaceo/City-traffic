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
Central Post Office, one seed, one recorded hour at 0.5 s steps (about 7,600 cars), measured on this busy
shared machine: the position file is 23 MB compressed, the overlap check takes about 17 s and the gridlock
check about 15 s.

## Tests
    python3 -m pytest -q tests
They build tiny road networks and run SUMO, in under a minute.
