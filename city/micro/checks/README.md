# Automatic checks

These programs look at a SUMO road network, or at a finished simulation, and say what is wrong with it.
*SUMO* is the free traffic simulator we use. A *net file* is its road map.

## The checks
| File | Question it asks |
|---|---|
| `signals.py` | Do two traffic-light greens send cars into each other? Is a turn never green? No yellow? |
| `accounting.py` | Are any cars lost? scheduled = entered + waiting outside; entered = finished + still driving + removed |
| `overlaps.py` | Did two cars ever occupy the same spot? |
| `gridlock.py` | Is there a ring of cars each waiting for the next, so nobody can ever move? |
| `service.py` | Is there a turn that cars need but (almost) none ever get through? |

## Run them
    python3 run_checks.py --net NET --routes ROUTES --run-dir s42 --run-dir s43 --run-dir s44 --simulate

`--simulate` runs SUMO first and records everything into those folders. A *seed* (42, 43, 44 here, ASSUMED)
fixes the simulator's dice, so a run can be repeated. To compare with the unchanged version, add
`--control-dir` (three times) and `--control-net`.

Answers: **PASS**, **FAIL**, or **INCONCLUSIVE** ("I cannot tell", which is not a pass). **INSPECT** means a
person must look. The program's exit code is 0, 1 or 2 in the same order. **ALERT** lines never decide.

Traffic lights only:

    python3 signals.py check NET
    python3 signals.py fix NET NEW_NET --tl LIGHT_ID      # writes a copy; only 'G' becomes 'g'

`G` means "go, you have priority"; `g` means "go, but give way". SUMO does not make a `G` car give way.

## What a run folder must hold
`runfiles.sumo_options()` gives the SUMO options that write all of it. If something is missing, the check that
needs it says INCONCLUSIVE. If you start SUMO yourself, the positions need
`--fcd-output.attributes x,y,angle,speed,pos,lane` (every second or more often), and the trip and route outputs
need `write-unfinished true`.

## Limits (read before trusting a PASS)
- A PASS means "these checks found nothing", not "the junction is right". Nothing here was compared with a street.
- Overlaps are what SUMO sees once a second; a very quick crossing between two seconds can be missed.
- Rings: a car waiting to change lane beside a car in another lane is not linked to it. Every car counts as 5 m
  long (ASSUMED). A broken-down car is treated like a queued one.
- Blocked turns: the rule and its numbers are a PROVISIONAL draft. It needs three seeds and teleporting off.
  No turn has been confirmed legal on the street. A turn that never builds a queue comes out INCONCLUSIVE,
  so a busy junction with free right turns will rarely get a plain PASS. A very long green counts as one green,
  which makes the floor very low.
- Made for one junction or a corridor, not the whole city (the position file would be huge).

## Cost
One busy junction, one simulated hour, 3,600 cars, one seed, measured on this machine: SUMO takes 2.4 s
with recording (0.7 s without), the files are about 6 MB, and the checks take about 6 s.

## Tests
    python3 -m pytest -q tests
They build tiny road networks and run SUMO, in about half a minute.
