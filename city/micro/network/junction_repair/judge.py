"""Summarise each seed, then apply the written tests to matching sets of seeds."""
import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from cuts import PLACES, require
from shared import checks
import service
import summary

FIRST = (42, 43, 44)
LAST = (49, 50)
CARRY = (1, 2, 6, 8, 10, 11)
OTHER = {3: ["wall"], 4: ["allow", "ban"], 5: ["reverse", "zipper"],
         7: ["early", "late"], 9: ["curve"], 12: ["mapped"]}


def load(folder, seed):
    with gzip.open(folder / f"{seed}.json.gz") as f:
        row = json.load(f)
    require(row["seed"] == seed and row["checks"]["accounting"] == "PASS", "invalid run")
    for t in row["turns"].values():
        for window in t["windows"]:
            window["greens"] = set(map(tuple, window["greens"]))
    return row


def recurring(rows):
    hits = Counter(k for row in rows for k in row["pairs"])
    return {k for k, n in hits.items() if n >= 2}


def place(net, lane):
    return lane[1:].rsplit("_", 2)[0] if lane.startswith(":") else net.edges[lane.rsplit("_", 1)[0]]["to"]


def details(folder, seeds):
    p = int(folder.parent.name)
    net = checks.Net(folder / "net.xml")
    nodes = set(PLACES[p])
    if p == 4:
        nodes = {"joined"} if "joined" in net.junctions else nodes | {"8995093054", "14002450296"}
    arms = {k["from_lane"] for k in net.links if k["junction"] in nodes}
    rows = [load(folder, seed) for seed in seeds]
    for r in rows:
        r["strict"] = sum(r["overlap"]["by_place"].get("junction "+n, 0) for n in nodes)
        r["events"] = {k: v for k, v in r["pairs"].items()
                       if any(l.split(">")[0] in arms for l in k.split())}
        r["fronts"] = {place(net, g["lane"]) for g in r["groups"]}
        r["locks"] = r["fronts"] | {j for ring in r["rings"] for j in ring["junctions"]}
        r["local"] = r["locks"] & nodes
        r["neighbours"] = r["locks"] - nodes
        r["chokes"] = {c["road"] for c in r["choke"] if c["status"] == "FAIL"}
    return rows, nodes


def services(rows, nodes, control=()):
    results = {}
    for key, turn in rows[0]["turns"].items():
        current = [r["turns"][key] for r in rows]
        old = [r["turns"][key] for r in control if key in r["turns"]]
        demand = min(t["demand"] for t in current)
        jam = any(t["jam"] for t in current + old)
        verdict, cars, floors = service.judge(current, demand, jam)
        inspect = (verdict == "INCONCLUSIVE exit blocked" and bool(old)
                   and all(t["exit_share"] <= .5 for t in old))
        was = sum(t["through"] for t in old)
        now = sum(t["through"] for t in current)
        loss = was >= service.LESS_MIN and now < service.LESS * was
        results[key] = dict(target=turn["node"] in nodes, demand=demand,
                            passed=[r["passed"].get(key, 0) for r in rows],
                            verdict=verdict, queued=cars, floor=[round(f, 1) for f in floors],
                            inspect=inspect, alert=loss, was=was, now=now,
                            wait=max(t["max_wait"] for t in current))
    return results


def difference(rows, before, key):
    return [sorted(a[key] - b[key]) for a, b in zip(rows, before, strict=True)]


def judge(rows, before, turns, old):
    reasons = []
    recurring_before = recurring(before)
    new = recurring(rows) - set().union(*(r["pairs"] for r in before))
    prior = sum(n for r in before for k, n in r["events"].items() if k in recurring_before)
    after = sum(n for r in rows for k, n in r["events"].items() if k in recurring_before)
    if after * 10 > prior:
        reasons.append("residual")
    if new:
        reasons.append("new pair")
    if any(r["strict"] > b["strict"] for r, b in zip(rows, before, strict=True)):
        reasons.append("strict")
    if any(r["local"] for r in rows):
        reasons.append("stuck")
    if any(difference(rows, before, "neighbours")):
        reasons.append("neighbour")
    if any(difference(rows, before, "chokes")):
        reasons.append("choke")
    if any(t["verdict"].startswith("SERVICE LOSS") and
           (t["target"] or not old.get(k, {}).get("verdict", "").startswith("SERVICE LOSS"))
           for k, t in turns.items()):
        reasons.append("service")
    if any(t["target"] and t["demand"] >= service.MIN_DEMAND and not all(t["passed"])
           for t in turns.values()):
        reasons.append("zero")
    if any(r["checks"]["traffic lights"] != "PASS" for r in rows):
        reasons.append("lights")
    uncertain = any((t["target"] and t["verdict"].startswith("INCONCLUSIVE")) or t["inspect"]
                    for t in turns.values())
    return prior, after, sorted(new), reasons, uncertain


def table(path, rows):
    with path.open("w", newline="") as out:
        w = csv.DictWriter(out, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def collect(work, out):
    seeds_table, services_table, trials, ranges, pairs = [], [], [], [], []
    out.mkdir(exist_ok=True)
    for p in PLACES:
        root = work / str(p)
        names = ["base", "trial"] if p in CARRY else ["base"] + OTHER[p]
        batches = [FIRST, LAST, FIRST+LAST] if p in CARRY else [FIRST]
        for seeds in batches:
            before, nodes = details(root / "base", seeds)
            old = services(before, nodes)
            batch = "-".join(map(str, [seeds[0], seeds[-1]]))
            sets = {}
            for name in names:
                folder = root / name
                rows, target = details(folder, seeds)
                paired = (folder / "cars.xml").read_bytes() == (root / "base/cars.xml").read_bytes()
                turns = services(rows, target, before if paired and name != "base" else ())
                prefix = dict(place=p, case=name)
                sets[name] = rows
                if seeds != FIRST + LAST:
                    for r, b in zip(rows, before, strict=True):
                        counts = r["counts"]
                        seeds_table.append(dict(**prefix, seed=r["seed"], **counts,
                            through=r["through"], target_events=sum(r["events"].values()),
                            strict_target=r["strict"], strict_copy=r["overlap"]["overlaps"],
                            between=r["overlap"]["between_steps"], stuck_groups=len(r["groups"]),
                            target_locks=" ".join(sorted(r["local"])), neighbour_locks=len(r["neighbours"]),
                            new_neighbours=" ".join(sorted(r["neighbours"]-b["neighbours"])),
                            new_chokes=" ".join(sorted(r["chokes"]-b["chokes"])),
                            first_front=r["groups"][0]["lane"] if r["groups"] else "",
                            mean_s=round(r["mean"], 2), **r["checks"]))
                        for k, count in r["pairs"].items():
                            pairs.append(dict(**prefix, seed=r["seed"], pair=k, events=count,
                                              target=k in r["events"]))
                for key, t in turns.items():
                    if t["target"] or t["alert"] or t["inspect"] or t["verdict"].startswith("SERVICE LOSS"):
                        services_table.append(dict(**prefix, batch=batch, movement=key, **t))
                prior, after, new, reasons, uncertain = judge(rows, before, turns, old)
                local = [t for t in turns.values() if t["target"]]
                trials.append(dict(**prefix, batch=batch, recurring_before=prior, remaining=after,
                    events=summary.span([sum(r["events"].values()) for r in rows]),
                    strict=summary.span([r["strict"] for r in rows]),
                    through=summary.span([r["through"] for r in rows]),
                    local_lock=sum(bool(r["local"]) for r in rows),
                    copy_lock=sum(bool(r["locks"]) for r in rows),
                    loss=sum(t["verdict"].startswith("SERVICE LOSS") for t in local),
                    unknown=sum(t["verdict"].startswith("INCONCLUSIVE") for t in local),
                    inspect=sum(t["inspect"] for t in turns.values()),
                    new_pairs=len(new), reasons=", ".join(reasons) if name != "base" else "",
                    decision="baseline" if name=="base" else "FAIL" if reasons else
                    "INCONCLUSIVE" if uncertain else "diagnostic" if name!="trial" else "review"))
            if p in [4, 5, 7, 12]:
                cases = names[1:] if p == 4 else names
                metrics = dict(through=lambda r:r["through"], outside=lambda r:r["counts"]["waiting_outside"],
                               mean_s=lambda r:r["mean"], locked=lambda r:int(bool(r["locks"])),
                               local_lock=lambda r:int(bool(r["local"])))
                arms = {k.split()[0] for k,t in sets[cases[0]][0]["turns"].items() if t["node"] in target}
                for arm in sorted(arms):
                    metrics[arm] = lambda r, a=arm: sum(v for k,v in r["passed"].items() if k.split()[0]==a)
                for metric, fn in metrics.items():
                    groups = [[fn(r) for r in sets[n]] for n in cases]
                    ranges.append(dict(place=p, metric=metric, cases=" ".join(cases),
                        ranges=" / ".join(map(summary.span, groups)),
                        means=summary.span([sum(g)/len(g) for g in groups]),
                        full=summary.span(sum(groups, [])), verdict=summary.verdict(groups)))
    for name, data in [("seeds", seeds_table), ("service", services_table), ("trials", trials),
                       ("alternatives", ranges), ("pairs", pairs)]:
        table(out / (name+".csv"), data)
    print(len(seeds_table), "seed rows", len(trials), "case summaries")


if __name__ == "__main__":
    collect(*map(Path, sys.argv[1:]))
