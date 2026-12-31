# Lane "corridor44": the corridor with correct speeds, evidence and open questions as scenarios
Folder you own: city/micro/pilot/enebish/. You may also add small general features to city/micro/variants/ (keep its tests passing).
Read pilot/enebish/README.md (every version tried so far), variants/README.md and city/micro/evidence/junction_facts.csv.
Known state: version 4.2 passes at 25 % of the cars and jams completely in 1 of 3 runs at 50 %. Versions that jammed more were rejected.
1. Correct a fault of ours: five or six drawn pieces have a speed of 100 km/h only because the converter invents it where the map has no limit
   (edges.edg.xml: 134370583, 198492220, 32297473, 356298483#0/#1/#2 and any other you find). The rule is speed_limit() in
   city/scripts/build_inputs.py: no limit on the map means 60, ASSUMED. Change nothing else. Call it version 4.2s. Compare 4.2 and 4.2s at 25 and 50 %, seeds
   42, 43, 44, half-second steps as before. 4.2s replaces 4.2 whatever comes out, because it corrects an error; report the result plainly.
2. Open questions as scenarios on 4.2s (same trips, same drivers, three seeds, both loads), one at a time against the same base:
   merge priority M1/M2/M3; all-red time 0 and 2 s; the documented evidence rows of these junctions (for example the left arrow first at Enebish x Ekh Nyalkhas,
   right turn on red): use only what the evidence file states, with its date and reliability. Skip any that cannot be modelled honestly and say why.
   Judge with the variants tool's rule: SENSITIVE, ROBUST or CANNOT TELL. NEVER name a best scenario and never adopt one because cars flow better.
3. Why does it jam? For every jammed run find the FIRST standing car that starts the jam and what it waits for, then the next few steps, from the
   recordings. Sort causes into: drawing fault, rule fault of the simulator, real overload, unknown. Look for a cause that several runs share.
   If one drawing fault explains most of them, propose ONE repair with its pass test written before its runs (same three demands as version 4.3).
   Adopt nothing: put it behind a switch that is off, and report.
4. A picture of the failure for the owner: export one jammed 50 % run with the existing tools for the app in city/micro/viewer (its own file format), marked
   "UNVALIDATED DIAGNOSTIC SIMULATION" on screen, with short captions at the seconds where the jam starts and grows. Keep the file under 5 MB.
Limits: one simulation at a time. Do not run 75 or 100 %. Large recordings stay out of git. Every version goes into the README's table, failures too.
