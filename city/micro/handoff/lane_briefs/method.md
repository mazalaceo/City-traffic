# Lane "method": make method 1 run, without a way to cheat by accident
Folders you own: city/micro/compare/ and city/micro/learn/sequences/ (new). Everything else is read only.
READ: compare/METHOD_1.md (frozen: you may not change it; if something in it cannot be done, say so), DECISIONS.md, compare/README.md, learn/README.md, learn/learning.py, simulate.py,
network/working_v2/loadtest.py and control.py, handoff/prepare.py and drive.py (how earlier sequences were made; they contain old paths).
1. compare/: a judge for method 1. Input: a folder of finished sequences. One sequence = one observation; its three measured mornings are averaged inside it (two-level resampling as now).
   It must REFUSE: two observations with the same sequence seed; mornings of one sequence given as separate observations; seeds 42 or 7; fewer or more than the declared seeds; a pair whose cars, departure times or
   (translated) trip ends differ; maps, method file or code changed after the lock; a second judgement with other settings. Main measure decides, secondary can only reject, exactly as in the table.
   Report absolute numbers AND shares of scheduled cars for lifts, lifted cars, unfinished, never entered; delay lower/upper; trip time; distance; per sequence and in all. Standing cars if the files hold them.
   Keep the old tool and its tests working; old verdicts are not recomputed.
2. learn/sequences/: `make.py` (both maps' trip files for a seed from the 100 % trip tables, same ids and departures, ends translated with control.py, proof printed) and `run.py` (queue: sequence pairs in order, N simulations
   at once, default 3; starts a simulation only with 3,500 MB free memory and 2.5 GB free disk; resumable after a hard stop at any point: a sequence continues from its last finished morning; two copies cannot run together;
   failed simulation repeated once with the same seed, then reported). After a sequence: keep for the measured mornings compressed tripinfo, routes, log, plus days.jsonl; delete only its own raw files. Under 20 MB per sequence.
   `status.py`: finished mornings, hours used, estimate, problems; it must not show ratios between the maps before all pairs are finished.
   A hook for a later counter of standing cars: one function that builds the simulator command, so it can be swapped.
3. Tests: made-up sequences with known truth (equal maps, one 1.5 times worse, one clearly better, secondary failing with good delay, zero events, missing car, doubled seed, edited file). False "FAILED" for equal maps at most 5 % plus
   sampling error over 300 tries; chance of ACCEPTED for a true ratio of 0.8 and 1.0 with the spread in compare/noise_runs.csv. A stop-and-continue test on a tiny map must give byte-identical results to an undisturbed run.
4. Real proof: seed 101, both maps, 1 morning only, memory and seconds measured. Delete it afterwards: the real comparison must start empty.
README in plain words with the exact start command. REPORT.md at most 120 lines.
