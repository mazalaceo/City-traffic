# Lane "stand300": count every car that stands 5 minutes, while the city simulation runs
Folder you own: city/micro/learn/stands/ (new). Everything else is read only.
WHY. Owner decision (DECISIONS.md, point 3): count each car once that stands (below 0.1 m/s) without a break for 300 s, anywhere, also if it drives on later without being lifted. compare/README.md has the exact definition and a
reader for full recordings; a full recording of the city is far too large to keep. Count while the simulation runs.
1. Try at least two ways: (a) the normal sumo program writes its per-step output into a pipe and a small fast reader counts; (b) a small C++ program with libsumo that steps the same configuration and looks at each car every second
   (network/jams3/probe.cpp shows how it is built here). Choose by correctness first, then cost in seconds and memory. Beware: SUMO's own waiting time may restart at lane or road ends, at lifts or with other thresholds: prove it, do not trust it.
2. Hard condition: the traffic is unchanged. Trip times and lifts of every car must be identical with and without the counter (tiny map, one cut-out place, and one 30 % city morning, seed and options from a learned D_s42 run).
3. Output per run, small: car, start and end of each stand of 300 s or more, road at start and end, ended by: drove on / lifted / end of window; waiting outside the map listed separately, never mixed in. Totals as unique cars.
4. Cross-check with the full-recording reader of compare/ on a small case with creeping cars, long queues across many road pieces, lifts and a car that stands twice.
5. Spread: if time allows, count on the 15 mornings of D_s42 at the cost of one simulation at a time (about 7 minutes each); write every result at once, so a stop loses nothing. Spread between mornings against lifts and delay. No limit proposed.
Deliver a function with the same inputs as `sumo_command` / the runner in learn/simulate.py so that the learner can use it later. README in plain words, tests, REPORT.md at most 100 lines.
