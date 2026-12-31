# Lane continuity on v24

> **Status 2026-12-31: tool kept, no repair adopted.** Of 11 trial repairs, six broke the pass rule; five met it, but a closer look found
> a lane left without a feeder, a blocked turn or an unfinished check, so none is used.
> **The car counts are out of date:** the routes on v24 were planned with wrong speeds (`../../handoff/CHECKPOINT.md`, section 11).
> Rank the places again on v25 before repairing anything. The list of places where the drawing forces a lane change does not depend on speeds.

**SOFTWARE TEST only. No street validation or exam.** A car can pick a
lane on its approach. Can it then follow the drawn connections all the
way across the short roads, without sliding sideways? The proposed edits
are independent trials for review. Do not install the set.

## Repeat from this folder

Use Python 3.13 and SUMO 1.29. Set `V24` to the finished build directory
and `BENCH` to the frozen compressed net file. Both are read only.
Use a fresh work directory for a new study. The commands run sequentially.

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
python3 prepare.py "$V24" .work
python3 simulate.py .work
python3 audit.py .work
python3 classify.py "$V24" "$BENCH" .work results
python3 verify_plans.py "$V24" .work results
python3 compare.py .work results
python3 -m pytest -q
```

`simulate.py` and `audit.py` also take site numbers after the work
directory. Each site gets six separate runs. For a changed patch with
a fresh, unchanged control, both programs accept `--after-only`.
Use it only with the exact same cut, route file and control records. Use the whole set for
`compare.py`. To write a full-size review copy of just site 1 after
preparation, use the following command with a **new** output name.

```sh
python3 trial_copy.py "$V24/working.net.xml.gz" .work 1 .work/trial1.net.xml.gz
```

## Reading the tables

- VERIFIED from the v24 gate CSV, gates.json, finished nets and
  routes.rou.xml. The first 30 data lines of `results/movements.csv`
  rank complete movements. A road is one direction of an edge. A
  movement here goes from the approach along **every** listed short
  road to the exit. `survey.py` matches consecutive whole edge IDs and
  counts a vehicle once per movement in the scheduled hour. A car may
  contribute to more than one movement. The plans are ASSUMED demand.
  Zero means no matching plan.
- ASSUMED grouping in `results/sites.csv`. Merge movements sharing an
  interior directed edge, even indirectly. Sum their car counts. Break
  row ties by road string, site ties by best row rank. A site can have
  multiple rows and multiple junctions. Opposite directions can form
  separate sites. The first ten sites plus the first ten rows set the
  trials. See PLAN.md for the rule written before the runs.
- VERIFIED from `checks/shortlanes.py`. Short means under 15 metres per
  edge. The search follows up to five short edges. CSV metres sum the
  interior lengths rounded to one decimal. Lane 0 is on the right.
  `links` groups lane pairs by junction in route order. For example
  `0>1` leads from lane 0 into lane 1. At `first_gap` the reachable
  lanes and the lanes required for the next turn are disjoint.
  `changes` is the minimum over the entire chain. `classify.py` also
  runs the gate search on the whole car graph for each isolated change.
  It stores only links touching short roads for this search, since a
  pair of long roads cannot occur in the chain. U-turns and closed
  passenger lanes are excluded by the same rules as the gate.
- VERIFIED from old_to_new.json and both nets. `benchmark` compares
  matched names after removing the new piece numbers and collapsing
  consecutive repeats. This is supporting evidence. The official
  `working_v2/gates.py` matches positions and directions instead.
  `before_rename` uses the piece index in old_to_new.json to recover
  the conversion names. A name with `~2` is the third piece. A name
  without a match retains its own ID except for the collision suffix
  `+new`. The leading sign denotes direction. The number after `#`
  distinguishes pieces of a way (a mapped line). These names describe
  model provenance. They do not establish physical lane arrows.
  `split`, `drop` and `ramp` record the clues, including ties.
  `split_node` shows the new endpoint on the continuing way.
  `uncertain_split` flags an earlier match without that continuation.

## Causes and proposed repairs

ASSUMED triage in priority order. These categories describe evidence in
the files. The converter can choose connections using source arrows.
A lane count or a connection alone cannot establish that an arrow was
mapped, or that the road narrows on the street.

| Evidence | Hypothesis and proposed response |
|---|---|
| A short road had an AddedOnRampEdge or AddedOffRampEdge name before renaming | Converter ramp. Redirect one existing approach link into the lane that already serves the ramp. |
| An old road at least 15 m long became multiple pieces, and two of its pieces on the same signed way meet at a new endpoint ID beside the short road | New junction. Carry the needed lane across the cut, keeping the side street and its turns. A renamed or joined node can mislead this test. |
| A lane count falls within one signed way ID before renaming | Possible narrowing. Keep the reduction and feed the surviving lane upstream. Decline the edit if another movement would have to weave instead. |
| Remaining disjoint lane sets | Converter assignment and source arrows are unresolved. Review the arrows before attributing a cause. Reassign an existing landing to meet the next departure. |
| Source lane arrows, if confirmed | MAPPED evidence would constrain which approach lanes can turn. Keep the arrows and change only the receiving lane if consistent. Otherwise leave the case open. |

VERIFIED sources for the limits are the finished net fields,
`working_v2/build.py` and changes.csv. The build can supply default lane
counts. A road name inherited from OpenStreetMap gives no street width.
Source lane arrows and real physical narrowing stay unknown.
No counts, permissions or legal road turns are inferred from traffic.

## What changes

VERIFIED implementation in `prepare.py`, `patches.py` and
`trial_copy.py`. A cut-out copies every junction along the selected
paths, all its approaches and exits, complete signal groups, internal
lanes (the paths inside intersections), and right-of-way tables.
The outer ends are boundaries where cars enter or leave.

ASSUMED trial choices are in CHANGES, by site. For each selected
approach keep its departure lane and turn, and move the receiving end
of an existing connection to a lane serving the next turn. Sites 1
and 4 address two approaches. At site 3 the side approach follows the
same receiving lane as the other approach, then one existing link from
that lane reaches the exit. The lane choices were fixed before simulation.
A lane left without an incoming link is grounds to reject a trial.

VERIFIED from the build checks. `results/patches/*.con.xml` uses
netconvert delete and replacement pairs. Applying an addition alone
would leave both paths. The tool runs netconvert on the finished
cut-out and checks the exact resulting link set. It copies back only
the edited junctions, internal paths, conflicts and connections.
Ordinary edges, boundary lengths and light programs stay as supplied.
Netconvert redraws the internal curve and recalculates who yields.
If the new link would allow a higher speed, a second conversion
limits it to the original speed. A lower curve limit is retained.
The saved net must match the expected links and speeds. A change
to the ordinary roads, light programs or receiving lane permissions
stops the build. At site 6 the tool also supplies the existing 24 cm
road's lane shapes to keep internal connections attached. Use the
tool to apply a patch. A general netconvert rebuild can redraw roads.
The full-size writer checks junction records, ordinary roads and light
programs against the cut before publishing to a new output file.
`results/links.csv` shows replacement and collateral changes. Speeds
are metres per second. The direction code `s` means straight and `L`
means partially left. A state change from `M` to `m` gives the crossing
path priority over the listed turn. See the separate lane columns to
tell which links actually moved. `results/conversion.txt` keeps warnings
from the final netconvert call for each trial. It includes warnings
for the ends of the cut and for intermediate geometry. Only the
edited junctions are copied from that intermediate net.

## Interpreting the software tests

ASSUMED boundaries. Keep every contiguous visit, including single-road
visits, cross traffic, return visits (ID suffix .1, .2 and so on), and
local trip ends. A return gets a separate simulated car. Use the plan's
departure second for every visit. For a cut start, drop the old start
position and speed and use SUMO defaults. For a cut end, drop the old
arrival position. A vehicle can be waiting to enter at second 3599.
This test cannot represent upstream timing, spillback from outside,
or the actual time between repeat visits.

VERIFIED from `verify_plans.py`. A second scan matches routes at the
first short road. It independently splits trips at missing turns and
compares every local ID, departure second and route to the copied plan.

VERIFIED from `simulate.py`, `audit.py`, `compare.py` and the project
checks. Both versions use one route file. SUMO records every second
through 3599. Teleports are disabled and collisions only warn.
The audit checks recorded seeds and file names. It matches entered
vehicles across trip records, driven routes and last positions.
The comparison checks file fingerprints (SHA-256) against the audit
to catch a changed input or results from different runs.
`results/flows.csv` shows cars through by seed, before (b) and after
(a). Include each turn and every longer contiguous chain in a visit.
For unfinished trips use exit times and the last lane to exclude a
car still inside the last junction. Means are rounded for display
only. Zero before has no relative loss, even if demand went unserved.
A movement with one baseline car can fail by losing that car.

- `checks.csv` gives one row per run. The `delayed` column counts
  entered visits that started later than scheduled. Visits still waiting
  outside are counted separately. `checks.txt` preserves the
  checkers' explanations, including alerts. Stuck means a front that
  never resumed. Gridlock means a ring of cars waiting on each other.
  Choke (slow strangling) looks for sustained loss of flow with a queue.
- `blocked.csv` uses all junctions, including unsignalized ones, and
  compares against controls. The three car counts here cover sustained
  queue windows only. A turn can be inconclusive with no such window.
  `NOT DEMANDED` is the checker's label for fewer than ten planned cars.
  See the checks README for limits.
- `details.json` and `pairs.csv` preserve car identities by seed. A lock key
  includes stuck kind, lane and head IDs, or the members of a ring.
  When both checks find a ring with identical members in one run,
  count it once and retain both reports in the log.
  Overlap pairs combine the rectangle test and SUMO. Estimated hits
  between recorded steps stay separate. New means absent in the same
  seed of the control. Lists of removed and worsened forced movements
  refer to the entire network for one trial at a time.
- `decisions.csv` separates the requested comparison rule on the target
  rows from adoption. `listed` counts all official rows at the site,
  `still_forced` counts unresolved rows there and `removed` counts
  removed movements on the whole net. `details.json` lists remaining
  ranks. A failed check, new forced movement, lost incoming
  lane coverage or unresolved safety evidence prevents adoption.
  No software result establishes real-world legality, capacity or safety.

## Local review bundle

The checkout metadata was read only. `recheck.bundle` contains the
correction commit based on the checkout at the start of this review. From the repository root, inspect
it with the following commands. The bundle contains no run directories.

```sh
git bundle verify city/micro/network/lane_continuity/recheck.bundle
git bundle list-heads city/micro/network/lane_continuity/recheck.bundle
```

## Optional checker tests without local sockets

VERIFIED test setup for this workspace. Some tests in the separate
checks folder use TraCI, a way to steer cars while SUMO runs. It normally
needs a local socket, a communication channel between two programs.
The lane experiments above use the SUMO executable directly and never
need this setup.

When sockets are disabled, the two `checker_driver` files let those
fixtures call the installed SUMO engine in the same process. The C++
file forwards the commands to libsumo. Python supplies the interface
used by the fixtures, including vehicle positions and light timings.
This is limited to calls used by these tests. No test or checker file
changes. This checks the fixtures and checkers. The socket interface
itself remains untested here. Run from this folder after making
`.work`, with the same thread limits as above.

```sh
S=$(python3 -c 'import sumo; print(sumo.SUMO_HOME)')
export LD_LIBRARY_PATH="$S/lib64:$S/../sumo_data/.libs"
g++ -std=c++17 -shared -fPIC -I"$S/include" checker_driver.cpp -L"$S/lib64" -lsumocpp -o .work/local.so
python3 checker_driver.py -q -p no:cacheprovider --basetemp=.work/checks-final ../../checks/tests
```
