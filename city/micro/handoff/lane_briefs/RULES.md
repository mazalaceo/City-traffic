# Rules for this work (read fully before you start)
Project: a car-by-car (SUMO 1.29) traffic simulation of Ulaanbaatar. Read city/micro/ARCHITECTURE.md, then the README of
each folder you touch. Your brief is TASK.md. Another engineer reviews everything you write; nothing here is final.
- Work only in the folders your brief names. Everything else is read only. Never use git remotes, never push.
- Data (read only): /home/lane/data/bench (frozen benchmark), /home/lane/data/v24 (new map, NOT accepted), buildings, places.
- Some files were left out on purpose (traffic count tables, exam data). Do not look for them, rebuild them or ask for them.
- Never cut the number of trips, raise capacity, or choose an assumption because traffic then flows better. Never use
  teleports, impatience or jam options as a repair. Never swap one fault for another. Never loosen or skip a check.
- Mark every fact VERIFIED (source) / MAPPED (OpenStreetMap) / REPORTED / ASSUMED. Unknown stays unknown.
- Before a comparison run, write down the pass rule and your expectation. Report failures and null results plainly.
- Every simulation result is a SOFTWARE TEST, not traffic in Ulaanbaatar. No simulation here has passed an exam.
- The computer is shared and nearly full: at most ONE simulation or heavy process at a time, one thread, no city-wide run
  above 30 % of the trips, and no single run longer than 20 minutes. Never kill a process you did not start.
- Python 3.13 with sumolib, traci, numpy, numba, pytest. For pyarrow and shapely: PYTHONPATH=/opt/pylib. SUMO programs:
  /usr/local/lib/python3.13/site-packages/sumo/bin. No network, no installs.
- Simple code, short plain comments: the owner is learning to code. Explain technical words in the README.
  No names of AI models, people or private folders in files. Tests with pytest, each file about a minute at most.
- Finish by writing REPORT.md in the top folder: what you built, files, exact commands with real output, test results,
  what is uncertain or not done, what in the brief was wrong. Do not claim anything you did not run. Commit locally with git.
