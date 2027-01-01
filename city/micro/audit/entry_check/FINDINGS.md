# What the entrance check changes

VERIFIED SOFTWARE TESTS, with exact commands and source fingerprints in the
evidence. No simulation has passed an exam. No street traffic was measured.
The full per-sentence audit is in JUDGEMENTS.md; its interpretations are ASSUMED.

VERIFIED known case, D/42016: total delay per due visit changes from 203.38323
to 66.49961 seconds. Outside waiting changes from 149.22549 to 12.33406;
road timeLoss changes from 54.15774 to 54.16555. These use the same denominator,
including visits still outside. Dividing road timeLoss only by entrants instead
gives 55.30234 versus 54.16555, because the first case admits fewer cars.
The 17.31 m entrance schedules 348 visits: 57 never enter in before, none in
control. Its accumulated outside mean is 1121.78161 versus 20.42241 seconds.
The maximum individual wait is 2527 versus 97 seconds. These are lower bounds
where visits remain outside, not forecasts of when those visits would finish.

VERIFIED exposure: control admits 57 more visits overall but fewer in six of
the eighteen five-minute windows. The per-window differences, control minus
before, are -1, 0, 11, 18, 2, 14, 16, 13, 25, 10, 14, 6, 3, -5, -18, -19,
-17, -15. A low late count can mean an earlier queue already cleared; it is
not by itself evidence of a new choke. Equal scheduled visits do not establish
equal time-varying entry exposure. Entry at a boundary is also not arrival at
the target crossing. Exposure comparisons retain both distinctions.

VERIFIED three-seed ranges (42016, 42017, 42018), seconds per due visit:

| Family | Outside before → control | Road before → control | Never entered before → control |
|---|---:|---:|---:|
| D_s42 | 145.482–149.225 → 10.650–13.532 | 46.786–54.158 → 51.512–54.166 | 57–63 → 0 |
| N_s42 | 190.283–194.906 → 9.310–11.212 | 49.614–51.248 → 53.763–56.019 | 124–126 → 0 |

VERIFIED: road delay is not identical in every seed. The large reduction in
outside waiting dominates the total-delay drop, while more visits enter.
No conclusion about independent mornings or street traffic follows.

VERIFIED another documented short-origin risk: the disabled Enebish
ordinary-ends trial puts 906 starts on a 4.8 m slip (`pilot/enebish/README.md:248-251`).
Its historical trip components are UNKNOWN; its overlap-based refusal remains.

VERIFIED counterexample to a blanket withdrawal: mapgap north has mean outside
waiting below one second on both maps, while road delay differs substantially;
south has both little outside waiting and little road delay. Other local cases
have long insertion waits. MEASUREMENTS.md retains both parts for every new
case, rather than calling every difference an entrance fault.

VERIFIED stronger counterexample, Enebish quarter-load base versus M2:
all 4,150 scheduled visits enter in every seed. Outside means are
0.036–0.045 versus 0.047–0.053 seconds per visit; road means are
121.818–129.774 versus 48.045–49.637 seconds per entrant. Every overall and
per-entrance five-minute count agrees in all three matched seeds. The original
finite-model sensitivity stands. This does not establish identical arrivals
at the target crossing, safe operation, or street capacity. M3 also admits all
visits but misses exact five-minute equality in one seed; that failed check
is kept rather than rounded away.

ASSUMED reading: the lane-count road-delay improvement must be withdrawn, as
its publication already says. Wider claims about service or a unique jam cause
need weaker wording when actual entry exposure differs or historical entry
records are unavailable. A new interpretation needs a new test with its rule
written first. Existing collision, overlap and lift rejections remain tied to
their original failure measures. None becomes an acceptance here.

VERIFIED limitations: six initial audit short-link trials used the one-car
site cut instead of the 600 m demand cut. Their records are quarantined and
excluded. Historical frozen-repair schedules and older loaded-time corridor
versions are not all recoverable from the retained programs. Unknown splits
remain unknown. Three-seed local supplements do not reconstruct independent
mornings, feedback outside the cut, or street traffic.
