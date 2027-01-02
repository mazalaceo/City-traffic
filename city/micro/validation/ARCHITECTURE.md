# Proposed validation framework
For board review. 2 January 2027. **A proposal: nothing here is approved, built or measured.** Background and rights: [FEASIBILITY.md](FEASIBILITY.md).
Numbers marked ASSUMED are starting values; the pilot replaces them *before* any exam is fixed.

Words used. **Calibration**: adjusting the model with data. **Validation**: checking it with other data. **Exam**: a check done once, on data nobody used before, with pass marks fixed in advance.
**Corridor**: a stretch of main road, for example 4 km. **Screenline**: an imaginary line across the city; we count all cars that cross it.

## 1. The parts
```
 OpenStreetMap ──► our editable road map ──► simulation ──► simulated journeys, counts, queues
                                                                        │
 own journeys (GPS, consent) ─┐                                         ▼
 own junction counts (video) ─┼─► quality check ─► split ─┬─► A calibration ──► tuning
 light timings (video) ───────┘     (no model seen)       ├─► B diagnosis ────► why is it wrong?
                                                          └─► C sealed exam ──► opened once
 Google / Firecrawl times ─► frozen store, connected to nothing
```
| part | rule |
|---|---|
| road map | stays OpenStreetMap. A correction needs evidence about the street, never "traffic flows better" |
| raw recordings | never in this public repository |
| quality check | done without looking at simulation results, with written reasons for every rejected recording |
| set A, calibration | may be used freely |
| set B, diagnosis | used to find causes. After that it can join A, never C |
| set C, exam | held by a person who does not work on the model. Only a fingerprint (SHA-256, a code that changes if the file changes) is published on the day it is stored |
| existing exam files | untouched. The version 3 exam was opened once for the static model and cannot serve again for a changed one |

## 2. Where, when, how often

### Corridors: chosen by type, before looking at simulated jams
If we picked only places where the simulation is bad (or good), the result would be unfair. Candidates, with rough one-way lengths of the named road in our map; exact ends, and which set each belongs to, are still to be decided:

| type | candidates |
|---|---|
| centre, east–west | Энх тайваны өргөн чөлөө (Peace Avenue), centre (4.6 km) |
| centre to south | Чингисийн өргөн чөлөө (4.7 km) |
| ring around the centre | Их тойруу (4.4 km) |
| parallel route to Peace Avenue | Нарны зам (7.2 km) |
| southern bypass | Наадамчдын зам (7.3 km) |
| ger districts to the centre | Баянхошууны гудамж (4.3 km), Чингэлтэйн гудамж (3.9 km), Дарь-Эхийн гудамж (5.1 km) |
| west | Толгойтын гудамж (4.2 km) |
| east | Хүннүгийн гудамж or Дүнжингаравын гудамж (a 4–7 km part) |
| quiet comparison roads | two roads with little traffic, to check plain driving speed |

Proposal: **16 corridors: 4 for A, 4 for B, 8 for C.** Each type appears in A or B *and* in C. Corridors in C share no road section, and no start or end place, with A, B or the older routes. Allocation inside each type is by a published random draw.
Long roads may be cut into separate corridors, with a gap between them.

### Times
| period | why | usable when |
|---|---|---|
| Sunday 06:00–08:00 | nearly empty roads: shows road and speed errors without traffic | now |
| weekday 07:30–09:30 | the only period our simulation has trips for | first round |
| weekday 12:00–14:00 | normal daytime traffic | after midday trips exist in the model |
| weekday 17:30–19:30 | evening, flows turned around | after evening trips exist in the model |

- **All five weekdays, in at least two different weeks.** The JICA report describes a number-plate rule that bans two last digits each weekday, so each weekday has different cars. Even–odd rules were also used for some weeks in 2026 ([ikon.mn](https://ikon.mn/n/3pcr), REPORTED). The rule in force must be checked before planning, and a car may not be driven on its own banned day.
- Avoid: school holidays, Цагаан сар, public holidays, heavy snow, crashes, closed roads. Record them as separate cases; do not silently delete them.
- Days are also split. C uses later weeks than A and B, so it tests new places *and* new days.

### How many runs?
Journeys on the same morning resemble each other, so ten journeys on one day are worth far less than one on each of ten days. Half-width of the 90 % range of the average time:

| ASSUMED spread between days / between runs on one day | 5 days × 2 runs | 10 days × 2 runs |
|---|---|---|
| small: 8 % / 12 % | ±11 % | ±7 % |
| medium: 12 % / 18 % | ±17 % | ±10 % |
| large: 20 % / 25 % | ±25 % | ±16 % |

To judge a 15 % error, ±17 % is too coarse. Plan on **10 weekdays × 2 runs in each direction**, and reduce it only if the pilot shows a small spread.
Time: 16 corridors × 10 mornings × 2 hours = 320 hours, if one driver manages two round trips per morning.

## 3. Primary evidence

### Recorded journeys
- A phone in a fixed holder records position about once a second. Recording starts and stops while parked; **the driver never touches the phone while driving** and obeys all rules. No racing, no fixed target time.
- Two kinds, never mixed. *Instructed* journeys follow a fixed corridor and test travel time. *Everyday* journeys, where volunteers drive as usual, show which road people really choose.
- Measured: time for the corridor and each section, moving time, standing time, where stops happen, actual path. Taxi and bus-lane use is noted.
- Privacy: written consent, no names, a random code per driver, the first and last 300 m (ASSUMED) cut off, raw tracks stored privately and deleted after an agreed time. Only group summaries are published. Mongolian law on location data must be checked first.

### Junction counts
- Filmed from a safe and permitted spot, with our existing [measuring tool](../observe/measure/README.md). Faces and number plates are not recorded as data; raw video stays private.
- Measured every 15 minutes: cars per direction (left, straight, right), buses and trucks separately, **the queue at the start and end of each green**, green and red times, and cars per lane per second of green while a queue is waiting.
- Two people count the same 15 minutes. If they differ by more than 5 % (ASSUMED), the count is repeated.
- **Trap: in a jam, a count shows how many cars got through, not how many wanted to.** So we also count further back, before the queue, and record how the queue grows. A count without queue information cannot be used for demand.
- Every screenline includes *all* roads that cross it at the same time. Otherwise a shift to a parallel road looks like missing traffic.

## 4. Simulated and observed times disagree: why?
One travel time can be wrong for four reasons, and two faults can hide each other. So we collect evidence that reacts differently to each cause.

| what we compare | wrong **demand** | wrong **road shape** | wrong **lights** | wrong **route choice** |
|---|---|---|---|---|
| time on empty roads | right | often wrong | only the waiting at red is wrong | right, if the path is fixed |
| length, lanes, allowed turns | right | **wrong** | right | right |
| green and red times | right | right | **wrong** | right |
| cars per second of green per lane, with a queue | right | wrong if lane width or shape is wrong | right | right |
| cars per hour through one junction, with a queue | right | wrong | wrong | right |
| total cars wanting to cross a whole screenline | **wrong** | right | right | right |
| how they divide over the parallel roads | about right | may be wrong, as a consequence | may be wrong, as a consequence | **wrong** |
| the path of everyday journeys | right | impossible path appears | right | **wrong** |
| where the error sits | many places | one place, all day | one light, changes with its program | one road too full, its neighbour too empty |

Demand can also be wrong in its *pattern* (right total, wrong start or end areas). That looks much like wrong route choice. Screenlines in two directions and everyday journeys help to separate them, but not always.

The table gives a suspicion, not proof. There is also a **fifth group**: driving style, parked cars, buses stopping, people crossing, police directing traffic, crashes. It is always considered, and "CANNOT TELL" is a valid answer.

### The order of checks
Each step removes one possible cause before the next.

1. **Data.** Same road, direction, time and weekday? Same start and end line? Is the gap larger than the uncertainty of both the observations and the simulated mornings? If not, stop: there is no proven disagreement.
2. **Road shape.** Compare length, lanes and turns with evidence from the street. Then compare empty-road journeys on a fixed path.
3. **Lights.** Put the *observed* timings into a cut-out of that junction, with the *observed* arriving cars. Demand and route choice are now given, so an error that remains is local: lights, shape or driving style. Cars per second of green separates lights from the other two.
4. **Route choice.** In the city model, compare the split over parallel roads and the everyday paths. Then force the observed split.
5. **Demand.** Only now compare screenline totals, counted before the queues. Trips are changed only through calibration on set A, never by hand.

### Proof by replacing one part
For each suspect, replace only that part with what was observed and run again on matched mornings (same cars, same chance numbers). Name a cause only if **all** are true:
- a direct measurement of that part disagrees with the model;
- replacing it alone removes at least half of the error (ASSUMED limit, to be fixed beforehand), with the 90 % range clear of zero;
- it also holds on other days, and other corridors do not become clearly worse;
- replacing the parts in a different order leads to the same conclusion. If not, report a *mixed* cause.

A change that improves times but contradicts the street is refused, even if it helps most.

### Test the method before trusting it
We can rehearse without outside data. One person secretly puts a known fault into a copy of the simulation: 20 % more trips, one missing lane, a light with wrong green, or drivers who ignore a parallel road; also two faults at once, and none. The copy then produces artificial "observations" with realistic noise.
Another lane, which does not know the answer, runs the steps above. We count right, wrong and "cannot tell".
Proposed mark (ASSUMED): at least 80 % of single faults named correctly and at most 10 % wrong alarms when there is no fault. This shows whether the *method* works, not whether our city model is right.

## 5. Exam rules
Fixed in writing and published before set C is collected.

| item | proposal |
|---|---|
| what is judged | average corridor time for each direction, weekday mornings; junction flows are judged separately |
| travel time mark | simulated within 15 % of observed (or 1 minute, if larger) on **more than 85 %** of corridor directions: 14 of 16. The UK guideline uses this rule ([review quoting TAG M3.1, 3.3.15](https://www.stalbans.gov.uk/sites/default/files/attachments/Planning%20Policy/Exa/SADCED42.%20Appendix%202.6%20-%20240409%20COMET%202014%20Base%20Year%20Model%20Review-SRN_FINAL%2012.04.24.pdf), REPORTED; read the original first) |
| junction mark | GEH below 5 in at least 85 % of cases (GEH is a usual measure of difference between two hourly counts; [Texas guidance](https://www.txdot.gov/manuals/des/tsp/chapter-13-microsimulation-analysis/13-5-calibration.html) uses it, REPORTED), on at least 6 junctions not used before |
| uncertainty | shown for every corridor. If the observation is less exact than ±15 %, that corridor is "not judged", and too many of those make the exam INCONCLUSIVE |
| simulation | at least 20 matched mornings with learned routes; cars lifted out of jams and cars that never finish are reported next to every result |
| old marks | the present exam's pass marks are not changed. This would be an additional, separate exam for the car-by-car simulation |
| after opening | the result stands. A changed model needs new data |

Why 8 exam corridors and not 4? If a model is truly good on 95 % of directions, it passes 14 of 16 with a chance of 96 %; a poor one (right on 70 %) still passes with 10 %. With 4 corridors (7 of 8 needed) the poor one passes with 26 %.
This treats directions as independent, which is too optimistic: the two directions of one road are related. So the true protection is weaker, and more corridors would be better.

## 6. Where it would live
| folder | content | public |
|---|---|---|
| `city/micro/validation/` | rules, corridor list, fingerprints, analysis programs, tests, group summaries | yes |
| `city/private/field/A`, `/B` | recordings for calibration and diagnosis | no |
| outside this machine, with the custodian | set C until the settings are frozen | no |
| `city/private/` (existing files) | driving times via Firecrawl: frozen | no |

Programs read a folder only when it is named explicitly, and a test fails if calibration code can reach set C.

## 7. Steps and gates
| step | needs | gate to the next step |
|---|---|---|
| 0. Board reviews this proposal; supplier is asked about rights | owner | decisions in the feasibility report |
| 1. Hidden-fault rehearsal | computer time after the present comparison | method reaches its mark, or is repaired |
| 2. Pilot: 2 corridors, 3 mornings, 1 junction | volunteers | real spread known; safe; privacy works. Pilot data belong to set A |
| 3. Write and freeze the rules, draw the corridors | pilot numbers | board approval |
| 4. Collect A and B, calibrate, find causes | 8 corridors | causes named or "cannot tell" |
| 5. Collect C in later weeks, freeze the model, open once | custodian | pass, fail or inconclusive: published either way |
| 6. Midday and evening | trips for those hours | a new round with the same rules |

Step 1 is the only one that can begin without people on the street. It waits for the running comparison, so it delays nothing.
