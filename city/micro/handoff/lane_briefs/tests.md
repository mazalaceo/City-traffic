# Lane "tests": automatic testing that catches false gridlock
Folders you own: city/micro/checks/, city/micro/run_tests.py (new), .github/workflows/ (new).
1. run_tests.py: one command that finds and runs every test folder under city/micro (they must run in separate processes: file names clash),
   a few at a time (option, default 2), with one clear table (passed / skipped / failed / seconds) and a non-zero exit code on any failure or
   if a folder has no tests. Options: --changed (folders touched since a git revision, plus the folders that import from them), --quick.
2. A GitHub Actions workflow running it on push (pinned versions from the READMEs; read-only permissions; no secrets; no data download).
3. checks/stuck.py says "unknown" for some front cars that queue across several very short road pieces: the car waits behind another whose
   road is full further on. Make it follow the chain to the real head and name it (full exit, red, gives way, circle). Tests first: a synthetic street
   with 5 m and 15 m pieces between junctions. Verdicts (locked or not) must not change, only the reasons; prove it on tests.
4. SUMO warns "no controlling detector" for some links of actuated lights (about 13 on the benchmark net at 30 %). Find out what
   it means for the green those links get, in SUMO's own documentation strings, code or a small experiment, and write a check that lists affected links.
   Report only; change no light.
5. A regression set "false gridlock": small synthetic nets for each fault we have met: a circle of cars inside a junction; a left-turner blocking
   the straight cars behind it; a merge starved by a wrong priority; a very short road between two junctions; a light with two conflicting priority greens.
   Each with a faulty and a healthy version; the checks must flag the first and pass the second, on seeds 42, 43, 44.
