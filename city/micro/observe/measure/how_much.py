"""How much video is enough?  Make up taps whose true answer we know, add human error, and see how wide the
ranges are for 5, 10 and 20 cycles.

    python3 how_much.py            (under a minute)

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
TRUE = dict(headway=STEADY, lost=sum(FIRST_FOUR) - 4 * STEADY)


def made_up_taps(cycles, seed, error=TAP_ERROR):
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
        steady = dice.gauss(STEADY, BETWEEN_GREENS)
        t = start
        for i in range(cars):
            t += uneven(FIRST_FOUR[i] if i < 4 else steady)
            tap(t, "car", lane=1, last=i == cars - 1)
    tap(10 + cycles * CYCLE, "green")           # closes the last cycle
    return sorted(taps, key=lambda x: x["t"])


def study(cycles, error, trials=100, draws=400):
    """For many made-up videos: typical width of the range, and how often the range holds the truth."""
    got = {name: dict(width=[], held=0) for name in TRUE}
    for trial in range(trials):
        m = measure.measure(made_up_taps(cycles, trial, error), draws=draws)
        for name, truth in TRUE.items():
            low, high = m[name]["range"]
            got[name]["width"].append(high - low)
            got[name]["held"] += low <= truth <= high
    return {name: dict(width=statistics.median(v["width"]), held=v["held"] / trials) for name, v in got.items()}


def main():
    print("Made-up traffic (ASSUMED): seconds between cars %.1f, start-up lost time %.1f s." % (
        TRUE["headway"], TRUE["lost"]))
    print("cycles  video    tap error | seconds between cars: +/-   holds truth | lost time: +/-   holds truth")
    for cycles in (5, 10, 20):
        for error in (0.0, TAP_ERROR):
            r = study(cycles, error)
            h, l = r["headway"], r["lost"]
            print("%5d  %4.0f min   %.1f s    |                 %.2f s      %3.0f %%     |      %.2f s      %3.0f %%" % (
                cycles, math.ceil(cycles * CYCLE / 60), error, h["width"] / 2, 100 * h["held"],
                l["width"] / 2, 100 * l["held"]))
    print("A range that says 95 % should hold the truth about 95 times in 100.  With few cycles it holds it less:")
    print("then the true uncertainty is larger than the range shows.")


if __name__ == "__main__":
    main()
