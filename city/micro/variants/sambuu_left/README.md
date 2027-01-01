# One unknown left turn at Гэсэр сүмийн уулзвар

> **Chief engineer's summary (1 January 2027).** Three whole mornings (two with main-road trips, one with building trips), each with the same cars under: give-way left turn, own arrow 8 s, own arrow 12 s, no left turn.
> Which rule gives the worst jam at this crossing changes from morning to morning (8 s arrow: 67 lifts in one, none in the other two; 12 s arrow: 24, 9 and none; give-way: 3, none and none; no left turn: none). So nothing may be concluded, and no rule is chosen.
> Only 17-38 simulated cars per morning (30 % of the demand) want this left turn; without it they drive 124 m less to 87 m more on average. It matters little for the city, much for the light's timing here.
> The automatic check for overlapping cars fails in all 18 runs, in the unchanged map too. To decide more, 20 matched mornings are needed (`../../compare/METHOD_1.md`) and, better, someone who looks at the real light.
> In the tests the rule "no other simulation may run" was removed for one-car trials only.

Every result is a SOFTWARE TEST. No simulation has passed an exam.
The real turn rule, arrow, stop lines and signal times are UNKNOWN.
Read PLAN.md before running. RESULTS.md gives the conditional conclusions.
REVIEW.md checks every brief/rule point and identifies partial work. Use
report.py for review tables; study.py's historical checkpoint text is retained
to preserve the exact executed measurement-code fingerprint.

VERIFIED (DECISIONS.md point 4 and TASK.md input labels): D uses main-road
trip ends and is the development reference; N uses building trip ends and
is the experimental track. Comparisons keep these two tracks separate.

VERIFIED (study.py): the study changes only the shared light and, for a ban,
the final left-turn connection and its internal path. It checks original text
bytes everywhere else. Lane counts, road speeds, departure times and trip ends
stay fixed. Effective service capacity can change with green allocation and
route redistribution; capacity was not measured on the street.
MAPPED (OpenStreetMap, supplied v25p): the west exit is Хувьсгалын зам;
Ж.Самбуугийн гудамж is east. Relations 5318059–5318069 do not establish
the actual rule. REPORTED (TASK.md): timing changed in 2022; widening was
planned in January 2025. Its outcome is UNKNOWN.

VERIFIED (SUMO file format and study.py): an edge is one direction of a road.
Internal edges lie inside a junction.
A connection joins two lanes. A phase is one set of lamp colours: G means
priority, g means give way, y means yellow, r means stop. An actuated light
can change green duration; its nominal cycle is the sum of listed durations.
A seed fixes the simulator's random draws. A matched block uses exactly the
same morning and seed in every case. Learned days are dependent observations.
A cut-out removes surrounding roads and changes arrival conditions.
XML is SUMO's tagged text format for maps and routes. JSON holds small lists
and records. A sparse patch saves only changed pieces. A process is one
running copy of a program; ending it releases its memory.
A fingerprint is a number calculated from file bytes to detect changes.

ASSUMED programs: arrows last 8 or 12 seconds, plus the existing 4-second
yellow, paid for from phase zero. The nominal cycle remains 90 seconds.
ARROW_8 and ARROW_12 are the PROTECTED cases; BAN_KEEP and BAN_REUSE are
the PROHIBITED cases. PERMISSIVE is the unchanged source.
The arrow also opens the southern entry gate; other paths keep service.
No all-red interval exists in the source, so none is invented. These choices
do not establish physically sufficient clearance: actual distances, speeds
and driver behaviour need observation. Current yellow time is preserved.
VERIFIED (source program): the permissive turn has no exclusive green.
Thus BAN_KEEP and BAN_REUSE are identical; no time is freed to reuse.

VERIFIED (saved programs), with alternative values ASSUMED:

| Case | Nominal phase durations, seconds | Nominal cycle | Sum of phase minima / maxima |
|---|---|---:|---:|
| PERMISSIVE, both bans | 26, 4, 26, 4, 26, 4 | 90 | 45–162 |
| ARROW_8 | 14, 4, 8, 4, 26, 4, 26, 4 | 90 | 57–162 |
| ARROW_12 | 10, 4, 12, 4, 26, 4, 26, 4 | 90 | 61–162 |

The exact cycle is variable in the source. Keeping its nominal length does
not keep every realised cycle identical. Adding a fixed arrow increases the
sum of listed minima; the sum of maxima stays the same. Actual cycle extrema
were not measured. This is a timing assumption,
not a measured controller. A fixed 90-second replacement for all cases would
also change PERMISSIVE and would not be today's unchanged-map replay.

ASSUMED routing uses the learner's Router.best, personal road tastes (5%),
30-second U-turn penalty, seed and original driver order, with empty-road
edge and internal times. Learned memory before morning 16 is unavailable;
this repeats the learner's search rule, not its lost belief table. Only cars
using the banned connection are searched again, between original trip ends.
No missing route is accepted. Unaffected routes and all vehicle attributes
are checked. Cut-out demand keeps every contiguous visit and original
departure, as in short_links; it is not a replay of city arrivals.

ASSUMED measurement definitions (implemented in study.py): a cohort is a
fixed group of cars. The junction cohort contains cars whose
original routes crossed either junction. The turner cohort contains original
users of the questioned left. Both groups stay fixed after a ban, including
cars whose replacement routes avoid the place. Their delay is whole-trip
delay, including time elsewhere in the city.

Delay means scheduled-to-arrival seconds minus a fixed, ASSUMED map-speed
reference on the original route (road edges only). It includes waiting
outside. Unfinished trips give a lower bound; their upper bound is infinity.
Lifts can make apparent arrival too early: their upper bound also stays
infinite. Infinite means that the stopping time and lifts leave the final
delay unknown. A 300-second stop is continuous speed below 0.1 m/s on an approach
or inside either junction, counted once per car. Turners' time is their
whole trip time, with the same unfinished-trip bounds. Detour is the signed change in
assigned road length; it can be negative because a learned route may have
avoided queues. Neighbouring load is assigned extra visits, not observed
throughput. These are not a reconstruction of the missing learned costs.
Lifts count log events, including repeated lifts of the same car. Long-stop
counts are distinct car IDs. No unique lifted-car shares were retained.

VERIFIED (source.local.xml topology), with street names MAPPED from its
attributes and TASK.md: the neighbour IDs in the load tables mean:

| Node | Road and role |
|---|---|
| 1707027309 | Их тойруу, south-west, both directions |
| 14137260706 | Их тойруу, incoming north-east arm |
| 1653176508 | Их тойруу, outgoing north-east arm |
| 950346736 | Хувьсгалын зам, west exit; name supplied by TASK.md |
| 3617523261 | Хувьсгалын зам, west entry; name supplied by TASK.md |
| 2496989315 | Ж.Самбуугийн гудамж, east exit |
| cluster_1653176526_8049208694 | Ж.Самбуугийн гудамж, east entry |

evidence/neighbours.json includes the exact model coordinates and edge IDs.

Run these commands from the repository root to recreate and verify this kept
study, with DATA set to the supplied read-only data root. The original build
and initial demand commands are recorded in the root REPORT.md.
No network or installation is used. One process, one thread, 1190-second
timeout per simulation, free -m >=4000 MB and no other SUMO process required.

```
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
python3 city/micro/variants/sambuu_left/restore.py --data "$DATA"
python3 -m pytest -q -p no:cacheprovider --basetemp city/micro/variants/sambuu_left/.work/pytest city/micro/variants/sambuu_left
python3 city/micro/variants/sambuu_left/resume.py --data "$DATA" --budget 10800
python3 city/micro/variants/sambuu_left/report.py
python3 city/micro/variants/sambuu_left/progress.py
python3 city/micro/variants/sambuu_left/audit.py --data "$DATA"
```

VERIFIED (study.py): each run saves a small atomic JSON record before its raw
outputs are removed. Restart repeats only an interrupted run. Fingerprints
reject changed inputs and code. Evidence stays below 2 MB; temporary files
stay below 400 MB. Finished raw outputs are deliberately not kept. Commands,
output fingerprints and check findings remain, and runs can be regenerated.
After temporary maps have been removed, recreate their exact bytes with
`python3 city/micro/variants/sambuu_left/restore.py --data "$DATA"`, then use
the run command to resume. Gzip is the packed file format; it stores a creation
time. evidence/gzip_headers.json preserves those times so fingerprints still
match after recreation. Do not overwrite the saved build manifest to resume.
After a memory stop in the city stage, use
`python3 city/micro/variants/sambuu_left/resume.py --data "$DATA" --budget 10800`.
It chooses the earliest unfinished declared block and prepares routes in a
separate process. Each case also gets a fresh Python process, releasing its
memory before the next case. The same study.py functions, inputs, seeds,
memory threshold and SUMO timeout apply. Repeat this command until it reports
that the next complete block cannot fit. Admission includes saved run times.
All shared checks are called unchanged on the complete local recordings.
City position recordings cover only the cut-out: checks cannot certify the
rest of the city. Such incomplete coverage is explicitly INCONCLUSIVE.
VERIFIED (checks/service.py): the blocked-turn check needs three distinct
seeds and teleporting off. Each source-comparable recording is checked on
its own, retaining the source lift setting, so its service result cannot
establish a pass. The study reports that limit rather than changing the rule.
The final path tests send one car at a time down every surviving local route
and entry lane, at three seeds, using the existing isolation program. Passing
only means those paths can work alone; it does not measure their capacity.

VERIFIED review limits (REVIEW.md): only PERMISSIVE had learned-demand cut-out
runs. Nominal cycle preservation is not preservation of every actuated cycle.
The checks preserve listed yellows and reject missing yellow transitions;
physical clearance remains UNKNOWN. Route-cost memory and actual neighbour
throughput are not reconstructed. The compute admission counts recorded run
times, excluding unrecorded preparation. Atomic rename is used for checkpoints;
power-loss durability was not tested. Only the current study.py source is
fingerprinted, not every imported dependency. The reviewed resume.py workers
flush checkpoint data and the parent directory to disk and record the writer's
fingerprint. A simulated flush failure preserves the prior checkpoint; actual
power-cut recovery remains untested. The historical records used atomic rename
without this extra flush. Deleted raw city outputs prevent
an independent remeasurement without new city replays.
