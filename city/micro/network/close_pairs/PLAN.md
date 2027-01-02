# Predeclared geometry and SOFTWARE TEST rules

Written before reading any new run. All numbers and numerical tolerances
below are ASSUMED. Input measurements are VERIFIED (named map or routes),
and imported centre positions are MAPPED (OpenStreetMap via v25p).
No simulation has passed an exam. Reality remains UNKNOWN without street evidence.

Inventory: distinct unordered pairs of external junctions with at least
3 distinct external neighbours each, linked by at least one lane shorter
than 5 m. Keep every direction and lane length. Connected pairs form one
group, including chains. Count each source vehicle once per pair/group.
Report any difference from the REPORTED 2,100 pairs without changing this rule.

Geometry rule, fixed independently of demand: estimate the crossing street
width at each end using the widest incident street not connecting the pair;
combine opposite directions, using explicit lane widths, then type widths,
then 3.2 m per lane. These are model widths, not surveyed kerbs. Sum the two
half-widths to estimate the occupied connector distance. A 5 m car plus a
2.5 m gap needs 7.5 m clear storage. A group is a join candidate only if
EVERY internal neighbour pair has centre distance no greater than the sum
of the half-widths plus 7.5 m and EACH internal directed lane is shorter
than 7.5 m. Geometry does not prove that it is one physical crossing.

Categories in precedence order: (b) any traffic light or controlled link:
list only, including the named slip lane; (c) at least 7.5 m of geometric
clearance despite a drawn lane shorter than 5 m: propose smaller outlines,
like widen_ring.py --keep, no automatic repair; (a) no lights and all geometry
screens pass: join possible, subject to every hard gate; (d) all others,
including missing widths/centres or ambiguous chains: unclear, no change.
Do not merge by traffic count. Do not reroute, remove or ban any turn.

Hard gates: identical reachable external street pairs and lane pairs except
same-street turnbacks; retained lanes, speeds, permissions, classes and
priorities; previously priority entry-to-exit paths remain priority; no far
lane endpoint movement (0.02 m rounding tolerance); length reduction at
most local endpoint displacement plus 0.03 m rounding tolerance; every new
lane path driven alone, every car finishes, no warning/collision; no new
warning versus the unchanged cut-out; XML outside permitted group junctions,
internal paths and incident street ends identical. Refuse any failure.
No city map is built in this study. The reusable tool may graft review patches
into a supplied map only on an explicit command, after all gates.

Selection: sort all groups used by more than 100 source vehicles; sample
12 with Python random.Random(20270102).sample, record before the first run.
No replacements for a refused group. Refusals have no accepted after case.
Use one_way/cut_area.py, a 300 m radius square about each group's centroid;
whole intersecting edges, all contiguous source-route visits, no sampling.
Original source IDs remain in the visit ledger; repeated visits use suffixes.
Entry times: scheduled departure plus upstream length/speed, no downstream
city queues. ASSUMED boundary model; it cannot establish real traffic effects.

Evaluation: 40 paired seeds 91001..91040. Same trips and fixed scheduled
entry times, no route learning. End at latest scheduled entry + 1800 s.
Lock-up screen: any scheduled visit unfinished, including waiting outside.
Record waiting to enter and road delay separately for finished AND unfinished
cars (unfinished values are lower bounds), never-entered cars separately,
and collisions by lane/place. No acceptance claim unless every hard gate
passes, all 40 pairs run, no new collision place and no greater count of
unfinished runs. Report nulls and failures; delays are descriptive only.
Expectation: many nulls; several sampled groups may be refused by lights,
geometry, movements or priority. One-area results cannot identify city causes.

Positive control: inventory includes 3166477699 + 10000000058348; attempted
join must retain the REPORTED 12 ways through in LOCKUPS.md. Failure is a
failure, never an excuse to weaken another gate. Slip lane nodes
158818796 / 1709516939 / 1601410428 are list-only if any light is present.

Use one heavy process at a time, one thread, 1200 wall seconds maximum per
process, check free -m for 4000 MB before each. Save each finished result
atomically and check input/code fingerprints before resume. Own files below
400 MB, evidence below 1.5 MB. No city simulation. No v25x is supplied at its
named data path: membership stays UNKNOWN unless an explicit repair ledger
identifies it; never infer absence from missing data. .git stays read only;
the runner owns the local commit. Reports live here, the only writable brief folder.

Earlier work: use short_links/RESULTS.md's warning that centre distance,
usable lane length and storage are different, and that edge reachability is
weaker than lane paths/priority. Unlike its signalized JOINED trials, do not
join lights or combine signal programmes; unlike its outcome-selected sites,
select this sample mechanically. Use one_way/join_pair.py's sparse text graft
as the starting point, copied here and extended; do not edit the original.

Inventory clarification before simulation: the named v25x data file is absent,
but add_lights/evidence/base.json identifies the published recipe as
junction_repair/provisional_v25p.json, places 8 and 10 in places.json.
Record crossing/incident-arm overlap with that ledger, without reconstructing
v25x or claiming a check of its actual bytes. Selection IDs/nodes stay frozen.

Before the first vehicle run: static gates refuse all sampled joins. Keep all
40 baseline seeds for each sampled area, but do not simulate refused repairs
as accepted after cases. Record the missing comparisons explicitly. For the
positive control, the converter's rejected inspection drawing has 12 street
ways; drive those lane paths alone as a diagnostic, retaining the independent
priority rejection. This does not waive any gate or admit a map.
