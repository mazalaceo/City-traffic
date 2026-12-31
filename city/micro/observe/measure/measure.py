"""Turn a CSV of taps (from tap.html, or from from_sim.py for a simulation) into measurements.

    python3 measure.py taps.csv [more.csv ...]
    python3 measure.py day3_x.csv --open-exam --reason "model frozen on ..."     # exam files only

THE DEFINITIONS (fixed before any footage existed; the same for street and simulation)
  A CYCLE runs from one "green" of the filmed light to the next.
  GREEN = yellow - green.  YELLOW = red - yellow.  RED = next green - red.
  ALL RED = the other road turns green - our red.  Only where that was tapped.
  A CAR CROSSES when its FRONT WHEELS cross the stop line.  Lane 1 is the lane by the right-hand kerb.
  L = the last car that was already standing in this lane when the light turned green (the last one you
  counted with Q).  Cars that arrive or move into the lane after that do not count, even if they have to stop.
  If you cannot see the back of the line, press L on the last car you could see standing.
      Changed 2026-12-31, before any footage.  Reason: the old rule, "the last car that had to wait",
      counted cars that joined after green.
  THE QUEUE of a lane in one green = the cars that crossed on green, up to L.  A car that squeezed in ahead
  of L is timed with the others.  If L itself crosses on yellow or red, every car on green is in the queue.
  No L: that lane and green is not used for the two numbers below.  Then they say "no data"; no other rule
  is used instead.
  SECONDS BETWEEN CARS (saturation headway) = average gap from the 4th queued car to the last one
  (gaps of cars 5, 6, 7 ...).  Gaps next to a big vehicle are left out.
  START-UP LOST TIME = (time of car 4 - green) - 4 x seconds between cars.
      Source for both: Highway Capacity Manual (TRB), field measurement at signals: the steady headway
      starts after the 4th queued vehicle, and the extra time of the first four is the start-up lost time.
      Timing at the front wheels is our reading of it from memory, NOT CHECKED against the manual.
  CARS PER CYCLE = all cars of a lane from one green to the next.  ON YELLOW / ON RED = by crossing time.
  A lane counts only from the first to the last green in which a car was tapped there.
  HOLES: a gap over 4 s inside a queue.  They are kept (the standard method keeps them), but they
  push "seconds between cars" up and can make the lost time negative.  The report says so; the MIDDLE gap
  (median) hardly moves with them.
  A cycle tapped "disturbed" is left out.  So is one whose light taps are not green, yellow, red.

RANGES (95 %): the whole cycle is the unit, never the single car.
  Averages: "jackknife t": the number is worked out again with each cycle left out in turn; how much it moves
  gives its uncertainty, widened by Student's t for the number of cycles.  (For a plain average over cycles
  this is exactly the textbook t-interval.)
  Median: cycles are drawn again and again (bootstrap) and the middle of the answers is given, widened for
  the number of cycles.  It is less reliable: with fewer than 10 cycles it is marked "probably too narrow".
  With fewer than 5 cycles no range is given.  how_much.py shows how often the ranges hold the truth.
"""
import argparse
import csv
import datetime
import math
import os
import random
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXAM_DATE_FILE = os.path.join(HERE, "exam_date.txt")     # one date, 2027-01-28, or empty
EXAM_LOG = os.path.join(HERE, "exam_log.txt")

MIN_CYCLES = 5          # fewer cycles than this: "too few" (ASSUMED)
FEW_CYCLES = 10         # fewer than this: the median's range is probably too narrow (ASSUMED, see how_much.py)
DRAWS = 2000            # bootstrap repeats for the median (ASSUMED)
QUEUE_NEAR = 10         # s; a queue count belongs to the green this close to it (ASSUMED)
HOLE = 4.0              # s; a longer gap inside a queue is a "hole" (ASSUMED)


# ----------------------------------------------- exam files --------------------------------------------------

def exam_date(given=None):
    if given:
        return given
    try:
        with open(EXAM_DATE_FILE, encoding="utf-8") as f:
            return next((line.strip() for line in f if line.strip() and not line.startswith("#")), None)
    except OSError:
        return None


def header(line):
    """(key, value) of a "# key: value" line, also after Excel has added commas or quotes.  Else None."""
    line = line.strip().strip('",')
    if not line.startswith("#"):
        return None
    key, _, value = line[1:].partition(":")
    return key.strip().lower(), value.strip().strip('",')


def is_exam(path, date):
    """By its name (day3..., or the exam date) or by the # lines at its top.  Prints nothing."""
    name = os.path.basename(path).lower()
    if re.match(r"day[ _-]?3", name):
        return True
    if date and (name.startswith(date) or name.startswith(date.replace("-", ""))):
        return True
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            for line in f:
                fact = header(line)
                if fact is None:
                    break                                   # the taps themselves are not read
                key, value = fact[0], fact[1].lower()
                if (key == "exam" and value == "yes") or (date and key == "date" and value == date):
                    return True
    except OSError:
        pass
    return False


def open_exam(paths, reason):
    """Write down that the exam files were opened, BEFORE anything is read from them."""
    with open(EXAM_LOG, "a", encoding="utf-8") as f:
        for p in paths:
            f.write("%s | %s | %s\n" % (datetime.datetime.now().isoformat(timespec="seconds"),
                                        os.path.basename(p), reason))


# ------------------------------------------------ reading ----------------------------------------------------

def read(path):
    """(facts from the # lines, taps sorted by time)."""
    meta, body = {}, []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            if header(line):
                meta.update([header(line)])
            elif line.strip():
                body.append(line)
    taps = []
    for r in csv.DictReader(body):
        taps.append(dict(t=float(r["time_s"]), event=r["event"], lane=int(r["lane"]) if r.get("lane") else None,
                         value=int(r["value"]) if r.get("value") else None,
                         big=r.get("big") == "1", last=r.get("last") == "1"))
    return meta, sorted(taps, key=lambda x: x["t"])


# ------------------------------------------------ cycles -----------------------------------------------------

def cycles_of(taps):
    """One record per green that can be used, and a list of the ones left out with the reason."""
    greens = [x["t"] for x in taps if x["event"] == "green"]
    lanes = sorted({x["lane"] for x in taps if x["event"] == "car"})
    queues = {}                                                     # (green number, lane) -> cars waiting
    for x in taps:
        if x["event"] == "queue" and greens:
            i = min(range(len(greens)), key=lambda k: abs(greens[k] - x["t"]))
            if abs(greens[i] - x["t"]) <= QUEUE_NEAR:
                queues[(i, x["lane"])] = x["value"]

    cycles, left_out = [], []
    for i, start in enumerate(greens):
        nxt = greens[i + 1] if i + 1 < len(greens) else None
        inside = [x for x in taps if start <= x["t"] and (nxt is None or x["t"] < nxt)]
        lights = [x for x in inside if x["event"] in ("yellow", "red")]
        order = [x["event"] for x in lights]
        if any(x["event"] == "disturbed" for x in inside):
            left_out.append((start, "marked disturbed"))
            continue
        if order != ["yellow", "red"] and not (nxt is None and order == ["yellow"]):
            if nxt is not None:
                left_out.append((start, "light taps are " + (", ".join(order) or "missing")
                                 + " (want yellow, red)"))
            continue
        yellow = lights[0]["t"]
        red = lights[1]["t"] if len(lights) > 1 else None
        c = dict(start=start, green=yellow - start, yellow=None, red=None, cycle=None, go=None, allred=None,
                 lanes={}, tapped={x["lane"] for x in inside if x["event"] == "car"})
        if red is not None:
            c["yellow"], c["go"] = red - yellow, red - start
            cross = next((x["t"] for x in inside if x["event"] == "cross_green" and x["t"] >= yellow), None)
            c["allred"] = None if cross is None else cross - red
        if nxt is not None:
            c["cycle"], c["red"] = nxt - start, nxt - red

        for lane in lanes:
            cars = [x for x in inside if x["event"] == "car" and x["lane"] == lane]
            on_green = [x for x in cars if x["t"] < yellow]
            marked = [x["t"] for x in cars if x["last"]]           # L, whatever the light was when it crossed
            queue = [x for x in on_green if x["t"] <= marked[-1]] if marked else []
            waiting = queues.get((i, lane))
            gaps = [queue[k]["t"] - queue[k - 1]["t"] for k in range(4, len(queue))
                    if not queue[k]["big"] and not queue[k - 1]["big"]]
            fourth = None
            if len(queue) >= 4 and not any(x["big"] for x in queue[:4]) and (waiting is None or waiting >= 4):
                fourth = queue[3]["t"] - start
            c["lanes"][lane] = dict(
                cars=len(cars) if nxt is not None else None, gaps=gaps, fourth=fourth, queue=waiting,
                excluded=max(0, len(queue) - 4) - len(gaps),
                on_yellow=sum(1 for x in cars if yellow <= x["t"] < red) if red is not None else None,
                on_red=sum(1 for x in cars if x["t"] >= red) if red is not None else None,
                no_mark=not marked and len(on_green) >= 5, big=sum(x["big"] for x in cars))
        cycles.append(c)
    # a lane only counts between the first and the last green in which a car was tapped there
    for lane in lanes:
        with_cars = [k for k, c in enumerate(cycles) if lane in c["tapped"]]
        for k, c in enumerate(cycles):
            if not with_cars or not with_cars[0] <= k <= with_cars[-1]:
                del c["lanes"][lane]
    return cycles, left_out


# ---------------------------------------------- the numbers --------------------------------------------------

def percentile(sorted_values, share):
    return sorted_values[min(len(sorted_values) - 1, max(0, round(share * (len(sorted_values) - 1))))]


# Student's t for a 95 % range (two sided), by "degrees of freedom" = cycles - 1.  Standard table.
T95 = {4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160,
       14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086}


def t95(freedom):
    return T95.get(freedom) or 1.96 + 2.4 / freedom          # beyond the table: close to within 0.01


def jackknife_range(used, value_of, value):
    """For an average: leave each cycle out in turn and see how much the number moves."""
    n = len(used)
    without = [value_of(used[:k] + used[k + 1:]) for k in range(n)]
    if any(v is None for v in without):
        return None
    middle = statistics.fmean(without)
    half = t95(n - 1) * math.sqrt((n - 1) / n * sum((v - middle) ** 2 for v in without))
    return value - half, value + half


def bootstrap_range(used, value_of, draws):
    """For a median: draw the cycles again and again; widen the middle part because cycles are few."""
    n, dice = len(used), random.Random(1)
    got = sorted(v for v in (value_of(dice.choices(used, k=n)) for _ in range(draws)) if v is not None)
    tail = statistics.NormalDist().cdf(-math.sqrt(n / (n - 1)) * t95(n - 1))
    return percentile(got, tail), percentile(got, 1 - tail)


def number(cycles, value_of, has, values=None, draws=DRAWS, median=False, count=False):
    """A number with its range.  value_of(list of cycles) -> value; has(cycle) -> does it tell us anything.

    values(cycle) -> the values of one cycle, for the spread.  count=True: it cannot be below zero."""
    used = [c for c in cycles if has(c)]
    if not used:
        return dict(n=0, value=None, range=None, spread=None, median=median)
    seen = [v for c in used for v in (values(c) if values else [])]
    out = dict(n=len(used), value=value_of(used), spread=(min(seen), max(seen)) if seen else None, range=None,
               median=median)
    if out["value"] is not None and len(used) >= MIN_CYCLES:
        out["range"] = bootstrap_range(used, value_of, draws) if median \
            else jackknife_range(used, value_of, out["value"])
        if count and out["range"]:
            out["range"] = (max(0.0, out["range"][0]), out["range"][1])
    return out


def mean_of(key):
    return lambda cs: statistics.fmean(key(c) for c in cs)


def measure(taps, draws=DRAWS):
    """All the numbers of one set of taps."""
    cycles, left_out = cycles_of(taps)
    lanes = sorted({l for c in cycles for l in c["lanes"]})
    out = dict(cycles=len(cycles), left_out=left_out, lanes={})

    def simple(get, count=False):
        return number(cycles, mean_of(get), lambda c: get(c) is not None, lambda c: [get(c)], draws, count=count)

    for key in ("cycle", "green", "yellow", "go", "red", "allred"):
        out[key] = simple(lambda c, key=key: c[key])

    def headway(pick, how=statistics.fmean):
        def gaps(c):
            return [g for l in pick if l in c["lanes"] for g in c["lanes"][l]["gaps"]]

        def value(cs):
            all_gaps = [g for c in cs for g in gaps(c)]
            return how(all_gaps) if all_gaps else None
        r = number(cycles, value, lambda c: bool(gaps(c)), gaps, draws, median=how is statistics.median)
        r["cars"] = sum(len(gaps(c)) for c in cycles)
        r["excluded"] = sum(c["lanes"][l]["excluded"] for c in cycles for l in pick if l in c["lanes"])
        r["holes"] = sum(1 for c in cycles for g in gaps(c) if g > HOLE)
        return r

    def lost(pick):
        def fourths(c):
            return [c["lanes"][l]["fourth"] for l in pick if l in c["lanes"] and c["lanes"][l]["fourth"] is not None]

        def value(cs):
            h = [g for c in cs for l in pick if l in c["lanes"] for g in c["lanes"][l]["gaps"]]
            f = [x for c in cs for x in fourths(c)]
            return statistics.fmean(f) - 4 * statistics.fmean(h) if h and f else None
        def contributes(c):
            return bool(fourths(c)) or any(c["lanes"][l]["gaps"] for l in pick if l in c["lanes"])

        r = number(cycles, value, contributes, None, draws)
        r["queues"] = sum(len(fourths(c)) for c in cycles)
        return r if r["value"] is not None else dict(r, n=0)

    out["headway"], out["headway_median"] = headway(lanes), headway(lanes, statistics.median)
    out["lost"] = lost(lanes)
    for l in lanes:
        def lane(key, l=l):
            def get(c):
                if key in ("on_yellow", "on_red") and c["cycle"] is None:
                    return None
                return c["lanes"].get(l, {}).get(key)
            return simple(get, count=True)
        row = dict(cars=lane("cars"), queue=lane("queue"), on_yellow=lane("on_yellow"), on_red=lane("on_red"),
                   headway=headway([l]), median=headway([l], statistics.median), lost=lost([l]))
        for key in ("on_yellow", "on_red"):
            row[key]["total"] = sum(c["lanes"][l][key] or 0 for c in cycles if l in c["lanes"])
        row["no_mark"] = sum(c["lanes"][l]["no_mark"] for c in cycles if l in c["lanes"])
        row["big"] = sum(c["lanes"][l]["big"] for c in cycles if l in c["lanes"])
        out["lanes"][l] = row
    return out


def text(r, unit=" s", places=1):
    """One number as words.  Never a value without its count, and a range or the reason there is none."""
    if not r["n"]:
        return "no data (0 cycles)"
    f = "%%.%df" % places
    spread = "" if not r["spread"] else "; single values %s to %s" % (f % r["spread"][0], f % r["spread"][1])
    if r["range"] is None:
        if r["n"] >= MIN_CYCLES:
            return f % r["value"] + unit + " (no range: it rests on one cycle only; %d cycles)" % r["n"]
        seen = r["spread"] or (r["value"], r["value"])
        return "TOO FEW cycles (%d, need %d): no range; seen %s to %s%s" % (
            r["n"], MIN_CYCLES, f % seen[0], f % seen[1], unit)
    few = ", probably too narrow" if r["median"] and r["n"] < FEW_CYCLES else ""
    return "%s%s  (95%% range %s to %s%s; %d cycles%s)" % (
        f % r["value"], unit, f % r["range"][0], f % r["range"][1], spread, r["n"], few)


def warnings(headway, lost):
    out = []
    if not headway["n"]:
        if headway["excluded"]:
            out.append("  no eligible gaps after car 4. Every candidate gap touched a big vehicle.")
        else:
            out.append("  no data: no green had 5 or more cars confirmed in the queue by an L mark")
    if headway["n"] and headway["holes"]:
        out.append(f"  WARNING: {headway['holes']} of {headway['cars']} gaps are holes (over {HOLE:.0f} s); "
                   "compare with the median")
    if lost["n"] and lost["value"] < 0:
        out.append("  WARNING: negative lost time. Check the gaps and fourth crossings before use.")
    return out


def report(name, meta, m):
    head = " ".join("%s: %s." % (k, meta[k]) for k in ("junction", "approach", "date", "source") if meta.get(k))
    lines = [f"== {name}", head, f"{m['cycles']} cycles used, {len(m['left_out'])} left out"]
    lines += [f"  left out: the green at {t:.1f} s, {why}" for t, why in m["left_out"][:10]]
    lines += ["", "The light"]
    for key, title in (("cycle", "cycle"), ("green", "green"), ("yellow", "yellow"), ("go", "green + yellow"),
                       ("red", "red"), ("allred", "all red")):
        lines.append(f"  {title:16s} {text(m[key])}")
    lines += ["", "Cars leaving a queue (all lanes together)",
              f"  seconds between cars   {text(m['headway'], places=2)}  [{m['headway']['cars']} gaps]",
              f"    middle gap (median)  {text(dict(m['headway_median'], spread=None), places=2)}",
              f"  start-up lost time     {text(m['lost'], places=2)}  [{m['lost']['queues']} queues]"]
    lines += warnings(m["headway"], m["lost"])
    for l, row in m["lanes"].items():
        lines += ["", f"Lane {l}" + (f"  ({row['big']} big vehicles)" if row["big"] else ""),
                  f"  cars per cycle         {text(row['cars'], ' cars')}",
                  f"  waiting at green       {text(row['queue'], ' cars')}",
                  f"  seconds between cars   {text(row['headway'], places=2)}  [{row['headway']['cars']} gaps]",
                  f"    middle gap (median)  {text(dict(row['median'], spread=None), places=2)}",
                  f"  start-up lost time     {text(row['lost'], places=2)}  [{row['lost']['queues']} queues]",
                  f"  crossed on yellow      {row['on_yellow']['total']} observed cars, per complete cycle {text(row['on_yellow'], '', 2)}",
                  f"  crossed on red         {row['on_red']['total']} observed cars, per complete cycle {text(row['on_red'], '', 2)}"]
        lines += warnings(row["headway"], row["lost"])
        if row["no_mark"]:
            lines.append(f"  note: {row['no_mark']} greens with 5 or more cars have no L mark "
                         "(right only if no car stood there at green)")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Measurements from a CSV of taps")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--exam-date", help="treat files of this date as exam files (or write it in exam_date.txt)")
    ap.add_argument("--open-exam", action="store_true", help="open exam files; needs --reason; is written down")
    ap.add_argument("--reason", default="")
    args = ap.parse_args(argv)

    # exam files first: nothing about them is read or printed unless the door is opened on purpose
    date = exam_date(args.exam_date)
    sealed = [p for p in args.files if is_exam(p, date)]
    if sealed:
        if not args.open_exam or not args.reason.strip():
            print("REFUSED: %d of these files belong to the sealed exam. Nothing was read or shown.\n"
                  "Only when the model is frozen: add --open-exam --reason \"why\"." % len(sealed))
            return 2
        open_exam(sealed, args.reason.strip())
        print("EXAM OPENED for %d file(s); written to %s" % (len(sealed), EXAM_LOG))
    for path in args.files:
        meta, taps = read(path)
        print(report(os.path.basename(path), meta, measure(taps)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
