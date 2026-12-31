# From a video of one light to numbers, in 10 steps

Film as `../GUIDE.md` says. Your video stays on your computer; nothing is uploaded.

1. **Film** one approach: stop line, the light and the waiting cars in one picture. Start by filming a phone clock
   with seconds. On an iPhone first set Settings, Camera, Formats, **Most Compatible**, or the computer may not
   play the file.
2. Copy the video to the laptop. Double-click **`tap.html`** (Chrome) and choose the video.
3. Fill in the junction, where the cars come from, and the date.
4. Go to the picture with the phone clock, type its time, press **at the picture on screen now**.
5. **First pass, the light** (play fast, then stop and step with `,` and `.`): `G` green, `Y` yellow, `R` red,
   `X` when the crossing road turns green (only if you can see it).
6. **Second pass, one lane at a time:** when the light has just turned green press `Q` and type how many cars are
   waiting. Then, each time a car's **front wheels** cross the stop line, press its lane number (1 = the lane by the
   right-hand kerb). Slow with `[`, and step picture by picture for the queue.
7. Right after a car: `L` if it was the **last one that had to wait**, `B` if it is a bus or truck.
8. Police, a bus blocking a lane, a crash: press `D`. That whole green is then left out.
9. Wrong key: `U`. Or correct it in the list under the video. Close the page whenever you like; open the same
   video to go on. When done, press **Export CSV**.
10. Run `python3 measure.py yourfile.csv`, or send the CSV.

A lane with **its own arrow light** obeys other colours: leave it out (or make a second CSV with that light).

## How much video?
`python3 how_much.py` tries this on **made-up** traffic (every figure ASSUMED), one lane, tap errors of 0.2 s:

| greens | video | seconds between cars | start-up lost time |
|---|---|---|---|
| 5 | 12 min | +/- 0.17 s | +/- 1.1 s |
| 10 | 24 min | +/- 0.13 s | +/- 0.9 s |
| 20 | 47 min | +/- 0.10 s | +/- 0.65 s |

Small tap errors hardly matter; the number of greens does. With 5 greens the range is also too narrow (it holds
the true value only about 8 times in 10). Real traffic may vary more than the made-up kind. **Aim for 20 greens.**

## The exam (day 3)
Do not tap or send it until the model is frozen. Tick "This is day 3", or write its date in `exam_date.txt`.
`measure.py` then refuses the file; `--open-exam --reason "..."` opens it and writes that in `exam_log.txt`.

## The same numbers from the simulation
    python3 from_sim.py ../../pilot/central_post/build/seed42 --edge e_in --out sim_east.csv
    python3 measure.py sim_east.csv
The exact definitions are at the top of `measure.py`. Tests: `python3 -m pytest -q tests` (needs node with
Playwright, ffmpeg, SUMO). A simulation measured this way is still **not validated**: that needs your videos.
