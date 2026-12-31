"""Are any cars lost?   scheduled = entered + waiting outside;  entered = finished + still driving + removed.

A "teleport" is SUMO lifting a stuck car off the road and putting it down further on.  A car that finishes its trip
that way is counted separately.  One SUMO habit: if the teleport started in an EARLIER second, summary.xml counts
the finish one second late.  That is allowed for, and nothing else is.
"""
import bisect
import collections
import re

import runfiles
from runfiles import Missing, result


def check_accounting(run_dir, route_files):
    try:
        steps = runfiles.summary(run_dir)
        trips = [dict(el.attrib) for el in runfiles.rows(runfiles.find(run_dir, "tripinfo.xml"), "tripinfo")]
        cars = runfiles.routes(route_files)
        used = runfiles.options_used(runfiles.find(run_dir, "summary.xml"))
        log = open(runfiles.find(run_dir, "sumo.log"), errors="replace").read()
    except Missing as why:
        return result("accounting", "INCONCLUSIVE", [str(why)])

    bad = []
    begin = float(used.get("begin", 0))
    departs = sorted(d for d, _ in cars.values() if d >= begin)

    def scheduled(t):
        return bisect.bisect_right(departs, t)

    # --- second by second, from SUMO's own summary ---
    for s in steps:
        t = s["time"]
        out, gone = scheduled(t), s.get("discarded", 0)
        if out != s["inserted"] + s["waiting"] + gone:
            bad.append(f"second {t:.0f}: {out} scheduled but {s['inserted']:.0f} entered + {s['waiting']:.0f} waiting")
            break
    for s in steps:
        if s["inserted"] != s["running"] + s["ended"]:
            bad.append(f"second {s['time']:.0f}: {s['inserted']:.0f} entered but {s['running']:.0f} driving + "
                       f"{s['ended']:.0f} ended")
            break
    last = steps[-1]
    if last.get("discarded", 0):
        bad.append(f"{last['discarded']:.0f} cars were thrown away without ever entering (that lowers demand)")

    # --- car by car, from tripinfo ---
    ids = [t["id"] for t in trips]
    if len(ids) != len(set(ids)):
        bad.append("a car appears twice in tripinfo.xml")
    unknown = set(ids) - set(cars)
    if unknown:
        bad.append(f"{len(unknown)} cars in tripinfo.xml are not in the route file")

    finished = [t for t in trips if float(t["arrival"]) >= 0]
    by_teleport = [t for t in finished if t.get("vaporized") == "teleport"]
    taken_off = [t for t in finished if t.get("vaporized") not in ("", None, "teleport", "end")]
    off = {t["id"] for t in taken_off}
    arrivals = sorted(float(t["arrival"]) for t in finished if t["id"] not in off)

    # the one-second teleport rule
    started = {}
    for car, t in re.findall(r"Teleporting vehicle '([^']*)';[^\n]*?time=(\d+(?:\.\d+)?)", log):
        started[car] = max(float(t), started.get(car, 0))
    late = sorted(float(t["arrival"]) for t in by_teleport if started.get(t["id"], float(t["arrival"])) < float(t["arrival"]))
    step = steps[1]["time"] - steps[0]["time"] if len(steps) > 1 else 1
    for s in steps:
        t = s["time"]
        now_late = bisect.bisect_right(late, t) - bisect.bisect_right(late, t - step)
        if bisect.bisect_right(arrivals, t) - s["arrived"] != now_late:
            bad.append(f"second {t:.0f}: tripinfo has {bisect.bisect_right(arrivals, t)} finished cars, "
                       f"summary has {s['arrived']:.0f}")
            break

    removed = int(last["ended"] - last["arrived"])
    last_late = bisect.bisect_right(late, last["time"]) - bisect.bisect_right(late, last["time"] - step)
    complete = used.get("tripinfo-output.write-unfinished") == "true"
    if complete:
        if len(trips) != last["inserted"]:
            bad.append(f"tripinfo has {len(trips)} cars, summary says {last['inserted']:.0f} entered")
        if len(trips) - len(finished) != last["running"] - last_late:
            bad.append(f"tripinfo has {len(trips) - len(finished)} unfinished cars, "
                       f"summary says {last['running']:.0f} driving")

    teleports = collections.Counter(re.findall(r"Teleporting vehicle '[^']*'; ([^,]*),", log))
    data = dict(scheduled=scheduled(last["time"]), entered=int(last["inserted"]), waiting_outside=int(last["waiting"]),
                finished=int(last["arrived"]), finished_by_teleport=len(by_teleport), driving=int(last["running"]),
                removed=removed, teleports=int(last.get("teleports", 0)), teleport_reasons=dict(teleports))
    lines = [f"at second {last['time']:.0f}: scheduled {data['scheduled']} = entered {data['entered']} + waiting "
             f"outside {data['waiting_outside']}",
             f"entered {data['entered']} = finished {data['finished']} + still driving {data['driving']} + "
             f"removed {data['removed']}",
             f"finished by teleport (counted apart): {data['finished_by_teleport']}; teleports: {data['teleports']} "
             f"{data['teleport_reasons'] or ''}"] + bad
    if bad:
        return result("accounting", "FAIL", lines, data)
    if not complete:
        lines.append("the run did not use --tripinfo-output.write-unfinished true, so cars could not be matched one by one")
        return result("accounting", "INCONCLUSIVE", lines, data)
    return result("accounting", "PASS", lines, data)
