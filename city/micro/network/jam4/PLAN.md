# Plan for the fourth jam, written before any replay

Diagnosis only. No map, demand, light or driver setting is changed. SOFTWARE TEST, no simulation
here has passed an exam. Written after reading the map and the brief's rough counts, before this
folder recounted the logs and before any recording was made.

## Words used here
- **Lift**: SUMO takes away a car that stood still for 300 s.
- **The place**: lanes that end at junction `cluster_1270396026_2513512815` or `1241686844`
  (the approach roads and the paths inside the two junctions). A lift counts here if its logged lane
  is one of them. The two other nodes of the same light are counted in a separate column.
- **Replay**: the same morning run again from time 0 with the same seed and settings.

## Questions
1. How many lifts per morning at the place, in each of the 60 saved mornings (4 families x 15)?
2. Which car stands long first, what is in front of it, and what is its next light?
3. Does the same thing happen in mornings with no lift at the place?

## Fixed selection rule (ASSUMED thresholds, our choice)
- Bad: at least 5 lifts at the place. Order: most lifts first, then earliest first lift, then name.
  Take up to 3 with different family/day. If fewer than 3 exist, fill with the next highest counts.
- Good: 0 lifts at the place in the whole morning. For each bad morning take, in this order:
  same family and day (other seed), else same family (other day), else same day (other family);
  ties by name. No good morning is used twice.
- Recording window: from 600 s before the bad morning's first lift at the place to 300 s after it.
  The good morning uses its partner's window.
- A replay is valid only if every lift anywhere in the city before the stop time (time, car, lane,
  reason) equals the saved log, in order. An invalid replay is not used.

## Things to test (guesses from the map, may all be wrong)
- H1: cars stand INSIDE a junction because a connecting road is too short to hold them
  (1.30 m, 0.42 m, 5.24 m; one car is ASSUMED to need 5 m plus a 2.5 m gap).
- H2: the 5.24 m slip road `108195270` waits at red and the queue reaches back into `1241686844`.
- H3: at `1241686844` (no light) a turning car cannot find a gap.
- H4: a car stands because it is in a lane that does not lead to its next road.

## Measures, the same for bad and good windows
A "long stop" is 100 s or more without moving (ASSUMED). For each window: first long stop (car,
lane, car ahead or conflicting car, next light); standing inside each junction; cars on the short
roads and the slip road; number of long stops; cars that passed.

## What counts as shown, suggestive, unknown (fixed now)
- **Shown (in this software)**: in all valid bad replays there is an unbroken, directly queried chain
  from the first lifted car back to one same kind of first blocker, AND that pattern is absent in all
  the good windows. It still says nothing about the real street.
- **Suggestive**: the pattern is in at least 2 bad replays and is clearly weaker or rarer in the good
  ones, or the chain has a gap.
- **Unknown**: anything else, including a pattern that good mornings show just as strongly.

Three bad and three good mornings are a small, hand-picked set. They are not a random sample.
