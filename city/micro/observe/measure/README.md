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
   **standing** in the lane. Then, each time a car's **front wheels** cross the stop line, press its lane number
   (1 = the lane by the right-hand kerb). Slow with `[`, and step picture by picture for the queue.
7. Right after a car: `B` if it is a bus or truck; `L` if it was **the last car that was already standing in this
   lane when the light turned green** (the last one you counted with `Q`). Cars that arrive or move into the lane
   after that do not count, even if they have to stop. If you cannot see the back of the line, press `L` on the last
   car you could see standing. (If the line does not get through on this green: the last one that did.)
8. Police, a bus blocking a lane, a crash: press `D`. That whole green is then left out.
9. Wrong key: `U`. Or correct it in the list under the video. Close the page whenever you like; open the same
   video to go on. When done, press **Export CSV**.
10. Run `python3 measure.py yourfile.csv`, or send the CSV.

A lane with **its own arrow light** obeys other colours: leave it out (or make a second CSV with that light).

## How much video?
`python3 how_much.py` tries this on **made-up** traffic (every figure ASSUMED), one lane, tap errors of 0.2 s.
"+/-" is the half width of the 95 % range. "Holds the truth" is how often that range really contains the true value;
it should be 95 %. **Before** = the first method (plain bootstrap), **now** = t-interval over greens (jackknife).

| data | greens | video | cars: +/- | holds the truth, before → now | lost time: +/- | holds the truth, before → now |
|---|---|---|---|---|---|---|
| plain | 5 | 12 min | 0.27 s | 84 → 94 % | 1.8 s | 85 → 95 % |
| plain | 10 | 24 min | 0.17 s | 90 → 95 % | 1.1 s | 90 → 95 % |
| plain | 20 | 47 min | 0.11 s | 92 → 95 % | 0.7 s | 93 → 95 % |
| rough | 5 | 12 min | 0.52 s | 81 → 94 % | 2.5 s | 83 → 94 % |
| rough | 10 | 24 min | 0.32 s | 90 → 94 % | 1.5 s | 90 → 94 % |
| rough | 20 | 47 min | 0.22 s | 91 → 94 % | 1.0 s | 92 → 94 % |

("cars" = seconds between cars. "rough" = more change from green to green, and some 5 s holes in the queue.)
Small tap errors hardly matter; the number of greens does, and so does how even the traffic is.
The ranges assume the greens are alike and independent; a change in traffic during the hour is not in them.
**Aim for 20 greens.**

## Two things the simulation shows that are not (yet) about the street
- **Pilot 2 holes, slip road and merge.** Right-turners leave the south queue for the slip road; in the north two
  lanes feed one and cars stop short to let others in. Video: do they share a lane? How many go straight, and merge?
- **KNOWN artefact: a standing car jumps sideways** into the next lane in 0.5 s (38 of 44 lane changes out of a
  queue on pilot 1 north, 57 of 61 on pilot 2 east). Do not compare gaps after such jumps with the street.

## The exam (day 3)
Do not tap or send it until the model is frozen. Tick "This is day 3", or write its date in `exam_date.txt`.
`measure.py` then refuses the file; `--open-exam --reason "..."` opens it and writes that in `exam_log.txt`.

## The same numbers from the simulation
    python3 from_sim.py ../../pilot/central_post/build/seed42 --edge e_in --out sim_east.csv
    python3 measure.py sim_east.csv
The exact definitions are at the top of `measure.py`. Tests: `python3 -m pytest -q tests` (needs node with
Playwright, ffmpeg, SUMO). A simulation measured this way is still **not validated**: that needs your videos.

## How to read the measurements

VERIFIED in `measure.py`. A cycle runs from one green to the next. Yellow and red totals include
crossings seen in the last usable cycle when both colour changes are known. The per-cycle averages
use only complete cycles. A gap is the time between two cars. The report distinguishes gaps left out
next to big vehicles from a queue with fewer than five confirmed crossings.

Start-up lost time is the average time to the fourth eligible crossing minus four times the reported
average gap. Each average uses all its own observations. A green can contribute to just one of them.
The range calculation leaves out one contributing green at a time and recalculates both averages.
If either average is missing there is no lost-time estimate.

VERIFIED in `from_sim.py`. A cut includes the start time and excludes the end, after moving SUMO's
light labels back one step. A missing position frame at green, a gap across a crossing or an
unresolved path stops export. A short exit can be crossed in one step. The exporter follows the
connecting lanes, using speed times the step length for travel over several pieces. It keeps track
of a bumper that entered before the cut if the front wheels have yet to cross. ASSUMED for the
standard SUMO step. A path of known length must fit the recorded distance, allowing 0.05 m for
rounding. With missing lengths, only a lower bound is known. Two possible paths stop the export. A change of lane just as a car enters the junction uses its last observed
approach lane. The nearest 20 standing cars by distance to the line are visible (ASSUMED).
Q and L use that same set. Only the first crossing of each queued car in that cycle can earn L,
and only in its original lane. The last such crossing gets the mark.

VERIFIED in `tap.html`. Display and exported clocks round to hundredths before splitting into
hours, minutes and seconds. The numeric video time in the CSV still uses milliseconds.
