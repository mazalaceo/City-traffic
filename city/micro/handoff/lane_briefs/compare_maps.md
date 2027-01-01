# Lane "compare_maps": one tested tool to compare two maps when chance is large
Folder you own: city/micro/compare/ (new). Everything else is read only.
WHY. Comparisons so far used five mornings and the number of lifted cars. Both are weak: lifts of the same morning vary from 24 to 393 with the seed, and SUMO lifts only
the FIRST car of a lane, so the count depends on how roads are cut into pieces. Scripts that do parts of the work: network/split_crossings/{chance,matched,learned_test}.py,
network/mapgap/{stands,area}.py.
BUILD
1. Measures per run, each defined in one sentence and computed from SUMO output: lifts; cars that stood 300 s ANYWHERE in the city, whether first in lane or not (a stand may continue
   across a cut between two road pieces); delay per car; cars not finished or never entered. A car lifted or unfinished must not make a map look better: say how each measure treats it.
   Find the cheapest SUMO output that gives the second measure exactly; prove it on a tiny made-up road where you know the answer by hand, cut in 1, 2 and 5 pieces.
2. Comparison of matched runs (same cars, departures, seed): ratio and 90 % range by drawing again. Mornings with several seeds share routes, so they are not independent: draw whole mornings
   and then seeds inside them, and show how much wider that is than the simple way. Answers: MET, BROKEN, CANNOT TELL. The limits come from a small file that must exist before the runs;
   the tool stores its checksum in the result and refuses a changed one. Invent NO limits: the owner decides them.
3. How many runs are needed? Use the finished counts in network/split_crossings/chance_*.csv and matched_N_s42.csv: for a true ratio of 0.5, 1, 1.25 and 2, how often would the tool give each
   answer with 5, 10, 15, 30, 60 runs? State the assumptions.
4. Test the tool with made-up data of known truth (equal maps must not be called BROKEN more often than promised), missing or empty inputs, unequal cars, one huge outlier, zero lifts.
Do not re-judge finished experiments and do not change their rules or texts. Runs: only small made-up ones, plus at most two city runs for run time.
