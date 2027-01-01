# Plan fixed before demand runs

ASSUMED study rules, 1 January 2027. All results are SOFTWARE TESTS. No simulation
here has passed an exam. Programmes are not ranked or recommended by outcomes.

## Evidence and location

REPORTED: `../../evidence/reported_lights.txt` contains named lights and one
removed light. The Хайлааст light is REPORTED in `junction_facts.csv` (2023,
page 34; right turn release September 2025). Its match at 47.94922, 106.91398
is only likely: the unnamed OSM way 198680844 leads towards the named station.
The audit must retain all unresolved names. A sure match requires a unique
named street intersection or an unambiguous landmark/street spatial match.
Names or source dates do not prove current street conditions.

## Fixed programmes and gates

VERIFIED input inspection: v25p already represents the target as one joined
junction, with 17 movements and no controller. Its internal paths have no
second stop light. No geometric joining or new connecting roads are needed.
ASSUMED: one static controller, offset zero, 90-second cycle. This is the
nominal cycle of neighbouring supplied controllers, whose real actuated
cycles vary. No demand or delay is used to choose durations.

ASSUMED: yellow 4 seconds, matching neighbouring nominal yellows. Clearing
time is ceil(maximum internal path plus a 5 m vehicle, divided by the slowest
speed on that path)) + 1 second. This is an optimistic moving-car clearance
screen, not a guarantee against a blocked exit. Apply the computed same time
to every change. Divide the remaining cycle equally between green stages.

1. `permissive`: opposite main-road approaches together, then opposite side
   approaches together; straight/right priority green, left yielding green.
2. `protected`: main straight/right, main left, side straight/right, side left;
   opposite lefts share a stage only if the existing conflict table permits it.
3. `equal`: each approach alone, equal green, all its movements priority green.

All programme choices are ASSUMED. Preserve every original movement, road,
lane, speed, shape, junction request and internal connection byte for byte.
Fail the build for unserved movements, conflicting priority greens, an active
yielding conflict with no applicable yield rule, missing yellow/clearing,
nonpositive green, a different cycle, or changes outside the exact whitelist.
Every turn must work alone; a demand run must not hide collisions or new jams.
The whole junction uses one stop line per incoming movement and no intermediate
signal; there is no connector between separately timed parts to trap a car.
Queue spillback and waiting inside still require explicit measurement.

REPORTED optional west-side right turn: `--west-right` holds movement 13 on
yielding green. Its identification as the reported approach is ASSUMED.
Build and safety-test the option for all programmes; the primary comparison
uses the ordinary three programmes. Do not present an unrun optional demand
comparison as tested.

## Matched experiment and limits

Use days 16–20 for N_s42, N_s7, D_s42, D_s7; unchanged cars, routes, departure
times, source seeds, end 5399 s and source options, including diagnostic lifts.
Do not run the earlier helper's two-process pool. One thread, one simulation
at a time, check `free -m` for >=4000 MB available before every run. Each run
has a 1190-second wall limit. At most three hours total experiment time;
persist elapsed time and finished results immediately for restart.

Order: isolated movement checks, then all N cut-outs, then D cut-outs, then
city at exactly the supplied 30% sample (26,352 scheduled cars). City order
is day-major, N_s42, N_s7, D_s42, D_s7; baseline then the three programmes.
Do not choose a favourable day or programme. The planned matrix is 80 city
runs and 80 cut-out runs. If the time ceiling precludes the complete matrix,
report INCOMPLETE, list missing comparisons and keep resumable state; never
replace the matrix with one or two mornings and call it evidence of success.

Before city runs, validate a baseline against the supplied full lift-event
sequence and trip outcomes. Any mismatch blocks causal comparison. Cut-out
baselines must reproduce a local >=300 s stop/lift on at least three N mornings
before their comparisons can judge this fault. Otherwise label them a failed
reproduction and retain their null/negative findings.

## Measures, pass rule, expectation

Record lift events here and within 450 m, distinct cars stopping >=300 s here
and nearby (including cars recovering), collisions, unfinished/undeparted
counts and shares, main-road through movement service and demand, internal
long waits, and delay for all scheduled cars and the fixed cohort whose routes
visit the crossing. Nearby differences are shown per approach, not hidden in
a city total. The delay lower bound includes departure delay plus measured
time loss; for never-entered cars it includes waiting from scheduled departure
to horizon. The upper bound on delay within the observation horizon assigns
the whole scheduled-to-horizon window to each unfinished or lifted car, as in
`../../compare/measures.py`. The upper bound on eventual delay is infinity for
any unfinished, never-entered or lifted car. Report both bounds explicitly.
Never substitute mean completed-trip duration for scheduled-car delay.

ASSUMED diagnostic success requires, on every matched completed morning and
every programme: fewer local lifts and >=300 s stops if baseline has any;
no new local collisions, nearby long-stop locations, increased unfinished
count, and main-road through service >=95% of baseline; observed city delay
ratio <=1.25, with censoring bounds shown. Zero baselines require zero events.
These conservative screens can reject; they cannot grant model acceptance.
Show each programme separately and only claim a property holds for all three
when every required pair is complete. No inference from one or two mornings.

ASSUMED expectation: evidence-supported signal control may reduce side-road
gap starvation, but short equal greens or protected stages may delay the main
road and move queues upstream. The sign of city effects is UNKNOWN. Cut-outs
may fail to reproduce the city fault because their boundary queues are absent.
Learning days are correlated: no independent-morning confidence interval or
acceptance claim will be manufactured. A finite city acceptance bound is not
available while eventual delays remain unbounded.

## Clock correction, before any city demand comparison

VERIFIED (`evidence/retired_equal/clock_checks.json`): nominal 12.5 s greens
execute as 12 s and 13 s at a one-second step, although the cycle stays 90 s.
Thus the original equal programme failed its exact equal-green requirement.
Its 14 completed cut-out results, old proofs and isolated checks are retained
under `evidence/retired_equal/`; none enters the corrected comparisons.

ASSUMED correction chosen from this clock measurement, without using delay:
equal gets 12 s green at every approach, 4 s yellow and 6.5 s nominal clearing.
The extra half-second is assigned to clearing, not to green. This preserves
90 s and the minimum 6 s clearing screen, with realised clearing of 6 or 7 s.
The other programmes stay unchanged. Rebuild and check both equal variants,
repeat their isolated and clock checks, then repeat every affected cut-out.
All diagnostic pass rules above stay unchanged. Original and replacement runs
both count against the experiment budget. The brief's strict before-demand
programme condition was not met for this correction; disclose the correction
and retain its history rather than calling the original equal test a pass.
