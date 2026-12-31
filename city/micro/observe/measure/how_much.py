"""How much video is enough?  Make up taps whose true answer we know, add human error, and see how wide the
ranges are for 5, 10 and 20 cycles.

    python3 how_much.py            (a few minutes)

EVERY number about the made-up traffic is ASSUMED.  The result shows how the method behaves, not how
Ulaanbaatar drives.  Real traffic may well vary more, and then the ranges will be wider.
"""
import math
import random
import statistics

import measure

# the made-up junction, all ASSUMED
CYCLE, GREEN, YELLOW = 140.0, 50.0, 3.0
FIRST_FOUR = (3.0, 2.4, 2.2, 2.1)       # s, gaps of the first four queued cars (start-up is slower)
STEADY = 2.0                            # s between later cars
BETWEEN_GREENS = 0.15                   # s, how much the steady gap differs from green to green
PER_CAR = 0.25                          # how uneven drivers are (spread of each gap, as a share)
QUEUE = (8, 16)                         # cars waiting at green, lowest and highest
TAP_ERROR = 0.2                         # s, a tap is this much early or late at most
ROUGH_BETWEEN_GREENS = 0.3              # the "rough" case: more change from green to green ...
HOLES, HOLE_S = 0.03, 5.0               # ... and 3 gaps in 100 are 5 s longer
TRIALS = 2000                           # made-up videos per line


def made_up_taps(cycles, seed, error=TAP_ERROR, rough=False):
    """Taps of one lane for this many cycles."""
    dice, hand = random.Random(seed), random.Random(seed + 100000)
    taps = []

    def tap(t, event, **more):
        x = dict(t=t + hand.uniform(-error, error), event=event, lane=None, value=None, big=False, last=False)
        x.update(more)
        taps.append(x)

    def uneven(seconds):                # a gap around "seconds"; the average stays "seconds"
        return seconds * dice.lognormvariate(-PER_CAR ** 2 / 2, PER_CAR)

    for k in range(cycles):
        start = 10 + k * CYCLE
        tap(start, "green")
        tap(start + GREEN, "yellow")
        tap(start + GREEN + YELLOW, "red")
        cars = dice.randint(*QUEUE)
        steady = dice.gauss(STEADY, ROUGH_BETWEEN_GREENS if rough else BETWEEN_GREENS)
        t = start
        for i in range(cars):
            t += uneven(FIRST_FOUR[i] if i < 4 else steady)
            if rough and i >= 4 and dice.random() < HOLES:
                t += HOLE_S
            tap(t, "car", lane=1, last=i == cars - 1)
    tap(10 + cycles * CYCLE, "green")           # closes the last cycle
    return sorted(taps, key=lambda x: x["t"])


def old_range(cycles, value_of, dice, draws=1000):
    """The method used before (plain bootstrap, middle 95 %), kept only to compare."""
    got = sorted(value_of(dice.choices(cycles, k=len(cycles))) for _ in range(draws))
    return measure.percentile(got, .025), measure.percentile(got, .975)


def headway_of(cycles):
    return sum(c["gap_sum"] for c in cycles) / sum(c["gap_count"] for c in cycles)


def lost_of(cycles):
    return sum(c["fourth"] for c in cycles) / len(cycles) - 4 * headway_of(cycles)


def study(cycles, error, trials=TRIALS, rough=False):
    """For many made-up videos: typical width of the range, and how often it holds the truth, new and old."""
    truth = dict(headway=STEADY + HOLES * HOLE_S if rough else STEADY)
    truth["lost"] = sum(FIRST_FOUR) - 4 * truth["headway"]
    got = {name: dict(width=[], held=0, old_held=0) for name in truth}
    for trial in range(trials):
        found, _ = measure.cycles_of(made_up_taps(cycles, trial, error, rough))
        rows = [c["lanes"][1] for c in found]
        rows = [dict(gap_sum=sum(r["gaps"]), gap_count=len(r["gaps"]), fourth=r["fourth"])
                for r in rows if r["fourth"] is not None]
        if len(rows) < measure.MIN_CYCLES:      # to be safe: too few greens with a 4th car
            continue
        dice = random.Random(trial)
        for name, value_of in (("headway", headway_of), ("lost", lost_of)):
            new = measure.number(rows, value_of, lambda c: True)["range"]
            old = old_range(rows, value_of, dice)
            got[name]["width"].append(new[1] - new[0])
            got[name]["held"] += new[0] <= truth[name] <= new[1]
            got[name]["old_held"] += old[0] <= truth[name] <= old[1]
    return {name: dict(width=statistics.median(v["width"]), held=v["held"] / len(v["width"]),
                       old_held=v["old_held"] / len(v["width"])) for name, v in got.items()}


def main():
    print("Made-up traffic (ASSUMED): seconds between cars %.1f, start-up lost time %.1f s." % (
        STEADY, sum(FIRST_FOUR) - 4 * STEADY))
    print("ROUGH also has: more change from green to green, and %.0f %% of gaps %.0f s longer (holes)." % (
        100 * HOLES, HOLE_S))
    print("holds truth = how often the 95 % range contains the true value: before (old method) -> now\n")
    print("data   greens  video   tap error | seconds between cars: +/-  holds truth | lost time: +/-  holds truth")
    for rough in (False, True):
        for cycles in (5, 10, 20):
            for error in (0.0, TAP_ERROR):
                r = study(cycles, error, rough=rough)
                h, l = r["headway"], r["lost"]
                print("%-6s %4d  %4.0f min   %.1f s    |               %.2f s  %3.0f -> %2.0f %%   |       "
                      "%.2f s  %3.0f -> %2.0f %%" % (
                          "rough" if rough else "plain", cycles, math.ceil(cycles * CYCLE / 60), error,
                          h["width"] / 2, 100 * h["old_held"], 100 * h["held"],
                          l["width"] / 2, 100 * l["old_held"], 100 * l["held"]))


if __name__ == "__main__":
    main()
