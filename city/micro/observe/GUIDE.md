# What I need from you, and how to record it

> **Status since 2026-12-31: optional.** No visits or filming are planned and the project does not wait for them. The questions below are
> recorded as **UNKNOWN**. We look for public sources (`../evidence/`) and otherwise run the same trips under several possible answers and
> report which results change. If you ever happen to pass one of these places, this page still says what would help.

You collect three things: **photos of the street**, **the timing of the lights**, and **video of cars leaving
the stop line**. Computers can't guess these. Everything else I can build without you.

**Safety first.** Stay on the pavement, well back from the kerb. Never stand in the road or on the island.
If anyone asks you to stop, stop. Ask before filming from a building.
**Privacy.** Film traffic, not people. Don't post the videos, and don't put them in the project's public
GitHub repository.

## When
| What | When | Why |
|---|---|---|
| Visit 1: photos and light timing | Any weekday now, 1 hour | Lanes and lights don't depend on school holidays |
| Visits 2 to 4: video | Tuesday to Thursday, from about 19 January | Schools seem to be on break until about 18 January (NOT VERIFIED: please confirm), so traffic now is too light |
| Don't film | Around Tsagaan Sar in February, on 8 March, heavy snow, a crash, or a police officer directing cars | Not a normal day. If it happens, note it down |

## Visit 1 at Төв шуудан: about 1 hour, no special position (most urgent)
1. **Photo of each of the 4 approaches**, taken from the pavement, showing the lane arrows on the road and the
   signs above. If snow hides the arrows, photograph the signs and write what drivers really do.
2. **Yes / no / don't know:**
   - From the west (from the Baruun 4 zam side), may you turn left to go north?
   - From the east (from the Сүхбаатарын талбай side), are there two left-turn lanes going south?
   - Does the bus lane reach the stop line? On which approaches?
   - May cars turn right on red? Do they?
   - May cars make a U-turn at the lights? From which side?
3. **One video of a traffic light, 12 minutes without stopping**, between 08:00 and 09:00. Fill the picture with one
   light, with another light or the crossing in view if possible. Then do the same between 17:30 and 18:30. This gives the real
   green, yellow and red seconds. Our plan is from 2022: 53, 17, 46 and 24 seconds, 140 in total.

## Visits 2 to 4 at Төв шуудан: video
Use the map `p1_tuv_shuudan.png`. **One position at a time.**

| Order | Position | Films | How long |
|---|---|---|---|
| 1 | B (north-east corner) | Cars from the east, approach 2 | 50 minutes |
| 2 | C (south-west corner) | Cars from the west, approach 4 | 50 minutes |
| 3 | D (south-east corner) | Cars from the south, approach 3 | 50 minutes |
| 4 | A (upper window) | Cars from the north, approach 1 | 50 minutes |

**Why 50 minutes?** The lights repeat about every 140 seconds, so 50 minutes shows about 21 greens. With fewer, one
odd green can change the answer. If you can only stay 25 minutes, that is still useful.

**Which hours?** 08:00-09:00 matters most, because that's the hour we simulate. In late January the sun
rises at about 08:35 (calculated), so the first half hour is dim. Make a 2-minute test first. If you can't see the cars, film
08:40-09:30, or 16:30-17:20 before sunset. How cars leave a queue can be measured at any hour when there is a queue.

**An upper window beats every street position.** From high up you see all lanes, and you stay warm. If one public window
shows several approaches, use only that and skip the corners. I haven't visited these places; they come from a map.

### Three different days, three different jobs
- **Day 1 and day 2 are for building.** I use them to adjust how simulated drivers behave.
- **Day 3 is the exam.** Film it, write down the date, position and time, and **don't send it to me or watch it for results** until I
  say the model is frozen. If I see it earlier, the exam is worthless.
  Write its date in `measure/exam_date.txt`; the measuring tool then refuses to open that day by accident.

## Settings and what a good video looks like (see `framing.png`)
- Phone sideways, 1080p, 30 pictures per second, no zooming, on a tripod or pressed against something solid.
- The **stop line across all lanes** must be visible, and at least 6 to 8 waiting cars behind it.
- A light in the picture if possible. If not, say "green" and "red" out loud when they change.
- Start by filming a phone clock with seconds, then don't stop the recording.
- Cold empties batteries fast: keep the phone warm until you start, and bring a power bank.
- An hour of 1080p video is about 4 to 8 GB (rough guess). Keep the originals.

**Send me the 2-minute test clip first.** I check it and tell you if the position works, before you spend an hour in the cold.

## Measuring the video yourself (optional)
Open `measure/tap.html` on a laptop, choose your video, and press a key when the light changes or a car crosses the
line. `measure/README.md` has the 10 steps. The video stays on your computer; you only send the small table it makes.

## No video possible? Counting by hand also works
Choose one lane. Start a stopwatch when the light turns green. Press "lap" each time a car's **front wheels** cross the
stop line, until the queue is gone. Repeat for 20 greens. Send me the lap times.

## The Энэбиш corridor: one trip, three stops (now useful)
The simulated corridor is paused until we know these facts. Most useful first. Film from the pavement, at rush hour if
you can. A left turn "with an arrow" means the left-turners get their own green arrow while the oncoming cars have red.

1. **Энэбиш avenue x Хувьсгалын зам, 47.92525, 106.89597.** First: is there a working traffic light at all? (Our map has
   one, but we found no other evidence.) If yes, film it for 12 minutes with the signal in view. Do left-turners get an arrow? Where do they wait inside the junction? How many lanes does each side have?
2. **Энэбиш x Эх нялхас, 47.92338, 106.88974.** Film the lights for 12 minutes. How long is the left arrow for cars
   coming from Баянбүрд?
3. **Where Энэбиш avenue and Их тойруу join before Баянбүрд, 47.92785, 106.90488** (`maps/merge_question.png`).
   Who goes first? How many lanes before and after? Is there a light or a sign?
4. On the way: is the avenue 3 or 4 lanes in each direction between stops 1 and 2? Does the Баянбүрд roundabout have
   traffic lights? Is there a public place from which you can see one of these junctions from above?

Maps: `corridor.png` and `p3_ekh_nyalkhas.png`.

## Second junction: Их Монгол уулзвар
Map: `p2_ikh_mongol.png`. If you pass by: photo of each approach, and one 12-minute video of a light. Also: coming from
**Их Монгол улсын гудамж**, do one or two lanes go straight across? That is where the priority conflict was.
