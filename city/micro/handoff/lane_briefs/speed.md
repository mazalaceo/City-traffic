# Lane "speed": make repeated-day learning cheaper without changing its answers
Folder you own: city/micro/learn/ (in your copy; the running jobs use another copy).
One morning on the new map (98,898 roads, 26,352 drivers) takes about 500-600 s in SUMO plus 65-120 s in our code, and 150 s to start. Twenty mornings
take over three hours, so few variants can be compared.
1. Profile start-up and our own part on a 5-10 % sample of /home/lane/data/v24/routes.rou.xml. Make them faster. The results must be bit-identical for the same seed (routes chosen, all
   numbers in days.jsonl except seconds): write that test first.
2. Reading SUMO output: smaller output files or streaming, same numbers.
3. Report which SUMO settings would change results (step length, threads, meso) and leave them as they are.
4. A restart test: stop after any morning, or in the middle of one, and continue: identical to a run without a stop.
5. A tidy comparison report for several arms and seeds (run.py --report): table with ranges, never the word "converged" unless the rule says so.
