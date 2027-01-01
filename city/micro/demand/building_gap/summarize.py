"""Summarize dependent software repeats without statistical acceptance claims."""
import json
from collections import Counter, defaultdict

from common import HERE, require, save
from study import write_csv


def main():
    evidence = HERE / "evidence"
    records = [json.loads(p.read_text()) for p in sorted(evidence.glob("morning_*.json"))]
    require(len(records) == 10, "need all ten matched route mornings")
    families, features, groups, locations, wait, junctions = {}, [], defaultdict(Counter), defaultdict(Counter), [], []
    for seed in (42, 7):
        selected = [r for r in records if r["seed_family"] == seed]
        require({r["day"] for r in selected} == set(range(16, 21)), "missing source days")
        for arm in ("N", "D"):
            family = f"{arm}_s{seed}"
            totals = Counter()
            runs = []
            for record in selected:
                info = record["arms"][arm]
                for run in info["runs"]:
                    totals.update(run["totals"])
                    runs.append(run["totals"])
                    for group, values in run["groups"].items():
                        groups[family, group].update(values)
                    locations[family].update(run["locations"])
            families[family] = dict(runs=len(runs), **totals,
                                    lifts_mean=totals["lifts"] / len(runs),
                                    lifts_min=min(r["lifts"] for r in runs), lifts_max=max(r["lifts"] for r in runs),
                                    delay_lower_mean_s=totals["delay_lower_s"] / totals["cars"],
                                    delay_upper_mean_s=totals["delay_upper_s"] / totals["cars"],
                                    waiting_mean_s=totals["waiting_s"] / totals["cars"],
                                    insertion_mean_s=totals["insertion_s"] / totals["cars"])
            for key in selected[0]["arms"][arm]["features"]:
                means = [r["arms"][arm]["features"][key]["mean"] for r in selected]
                positives = [r["arms"][arm]["features"][key]["positive"] for r in selected]
                features.append(dict(family=family, feature=key, mean=sum(means) / 5,
                                     day_min=min(means), day_max=max(means),
                                     positive_car_instances=sum(positives), route_car_instances=5 * 26352))
            for kind in ("local", "main", "other", "internal"):
                values = [r["arms"][arm]["edge_wait"].get(kind, 0) for r in selected]
                wait.append(dict(family=family, category=kind, waiting_s=sum(values), source_runs=5))
            node_totals = defaultdict(lambda: Counter(N=0, D=0, appearances=0))
            for record in selected:
                for row in record["junctions"]:
                    v = node_totals[row["node"]]
                    v.update({"N": row["N"], "D": row["D"], "appearances": 1})
            if arm == "N":
                for node, values in node_totals.items():
                    junctions.append(dict(seed_family=seed, node=node, **values,
                                          ratio_N_D=values["N"] / values["D"] if values["D"] else None))
    group_rows = []
    for (family, group), values in sorted(groups.items()):
        row = dict(family=family, group=group, **values)
        for key in ("cars", "lifts", "waiting_s", "unfinished", "delay_lower_s"):
            row[key + "_share"] = values[key] / families[family][key] if families[family][key] else None
        group_rows.append(row)
    write_csv(evidence / "features.csv", features)
    write_csv(evidence / "groups.csv", group_rows)
    write_csv(evidence / "edge_wait.csv", wait)
    write_csv(evidence / "junctions.csv", junctions)
    save(evidence / "summary.json", dict(status="VERIFIED SOFTWARE TEST", families=families,
                                         lift_locations={k: dict(v) for k, v in locations.items()}))
    access = [json.loads(p.read_text()) for p in sorted((evidence / "access").glob("access_*.json"))]
    if access:
        require(len(access) == 10, "need all ten refined access audits")
        access_groups, minor, added_nodes = defaultdict(Counter), {}, []
        for seed in (42, 7):
            selected = [r for r in access if r["seed_family"] == seed]
            for arm in ("N", "D"):
                family = f"{arm}_s{seed}"
                minor[family] = dict(mean=sum(r["minor_summary"][arm]["mean"] for r in selected) / 5,
                                     positive_share=sum(r["minor_summary"][arm]["positive"] for r in selected) / (5 * 26352))
                for r in selected:
                    for run in r["arms"][arm]:
                        for group, values in run["groups"].items():
                            access_groups[family, group].update(values)
            for r in selected:
                for row in r["junctions"]:
                    added_nodes.append(dict(seed_family=seed, day=r["day"], **row,
                                            ratio_N_D=row["N"] / row["D"] if row["D"] else None))
        access_rows = []
        for (family, group), values in sorted(access_groups.items()):
            row = dict(family=family, group=group, **values)
            for key in ("cars", "lifts", "waiting_s", "unfinished", "delay_lower_s"):
                row[key + "_share"] = values[key] / families[family][key] if families[family][key] else None
            access_rows.append(row)
        write_csv(evidence / "access/summary_groups.csv", access_rows)
        write_csv(evidence / "access/junctions.csv", added_nodes)
        save(evidence / "access/summary.json", {"minor_approaches": minor})
    mixture_dir = evidence / "mixtures"
    tests = [json.loads(p.read_text()) for p in sorted(mixture_dir.glob("N_*.json"))
             if not p.name.endswith(".failed.json")]
    mixture_rows, comparisons = [], []
    for family in ("N_s42", "N_s7"):
        for arm in ("starts", "ends", "both"):
            rows = [r for r in tests if r["family"] == family and r["arm"] == arm]
            if not rows:
                continue
            require(len({r["offset"] for r in rows}) == len(rows), "duplicate mixture seed")
            base, mixed = Counter(), Counter()
            for row in rows:
                base.update(row["baseline"])
                mixed.update(row["totals"])
                mixture_rows.append(dict(family=family, arm=arm, sumo_seed=row["settings"]["seed"],
                                         **row["totals"], wall_s=row["wall_s"]))
            keys = ("delay_lower_s", "waiting_s", "lifts")
            directional = (len(rows) == 3 and all(mixed[k] < base[k] for k in keys)
                           and mixed["unfinished"] <= base["unfinished"])
            source = next(r for r in records if r["day"] == 20 and r["seed_family"] == int(family.split("s")[-1]))
            offsets = {r["offset"] for r in rows}
            reference = Counter()
            for run in source["arms"]["D"]["runs"]:
                if run["offset"] in offsets:
                    reference.update(run["totals"])
            gap_change = {}
            for key in ("lifts", "waiting_s", "unfinished", "delay_lower_s"):
                gap = base[key] - reference[key]
                gap_change[key] = (base[key] - mixed[key]) / gap if gap > 0 else None
            comparisons.append(dict(family=family, arm=arm, repeats=len(rows), directional=directional,
                                    upper_below_control_lower=mixed["delay_upper_s"] < base["delay_lower_s"],
                                    totals=dict(mixed), control=dict(base), reference_D=dict(reference),
                                    gap_change_fraction=gap_change))
    if mixture_rows:
        write_csv(mixture_dir / "comparison_runs.csv", mixture_rows)
    if comparisons:
        save(mixture_dir / "comparison.json", dict(comparisons=comparisons,
             screens={arm: (len([r for r in comparisons if r["arm"] == arm]) == 2 and
                            all(r["directional"] for r in comparisons if r["arm"] == arm))
                      for arm in ("starts", "ends", "both")}))
    lines = ["# Conditional day-20 means: SOFTWARE TEST", "",
             "VERIFIED arithmetic on completed matched repeats only. No simulation has passed an exam.",
             "N/D controls use exactly the same seed offsets as each mixture row.",
             "A row with fewer than three repeats cannot pass the declared screen.",
             "Gap change is (N control minus mixture)/(N control minus D control).",
             "It is not a unique causal fraction and must not be added across arms.",
             "A missing positive N-D gap is shown as n/a, not clipped to zero.", "",
             "Upper delay bounds remain in comparison.json and outcomes.md.", "",
             "| Family | Move | Repeats | N/D/mix lifts per run | N/D/mix standing s/car | N/D/mix lower delay s/car | N/D/mix unfinished per run | Gap change: lifts / standing / lower delay / unfinished |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in comparisons:
        values = [row[k] for k in ("control", "reference_D", "totals")]
        lift = " / ".join(f"{v['lifts'] / row['repeats']:.2f}" for v in values)
        wait = " / ".join(f"{v['waiting_s'] / v['cars']:.2f}" for v in values)
        delay = " / ".join(f"{v['delay_lower_s'] / v['cars']:.2f}" for v in values)
        unfinished = " / ".join(f"{v['unfinished'] / row['repeats']:.2f}" for v in values)
        changes = [row["gap_change_fraction"][k] for k in ("lifts", "waiting_s", "delay_lower_s", "unfinished")]
        change = " / ".join("n/a" if v is None else f"{100 * v:.2f}%" for v in changes)
        lines.append(f"| {row['family']} | {row['arm']} | {row['repeats']} | {lift} | {wait} | {delay} | {unfinished} | {change} |")
    (mixture_dir / "means.md").write_text("\n".join(lines) + "\n")
    expected = {(family, arm, offset) for family in ("N_s42", "N_s7")
                for arm in ("starts", "ends", "both") for offset in (0, 1000, 2000)}
    expected.add(("N_s42", "replay", 0))
    actual = {(r["family"], r["arm"], r["offset"]) for r in tests}
    require(actual <= expected, "unexpected controlled case")
    coverage = dict(status="COMPLETE" if actual == expected else "INCOMPLETE",
                    expected_simulations=len(expected), completed_simulations=len(actual),
                    missing=[dict(family=f, arm=a, offset=k) for f, a, k in sorted(expected - actual)],
                    failed=[p.name for p in sorted(mixture_dir.glob("*.failed.json"))])
    save(mixture_dir / "coverage.json", coverage)
    display = []
    for record in records:
        if record["day"] == 20:
            for arm in ("N", "D"):
                for run in record["arms"][arm]["runs"]:
                    display.append((f"{arm}_s{record['seed_family']}", "supplied", run["settings"]["seed"], run["totals"]))
    display.extend((r["family"], r["arm"], r["settings"]["seed"], r["totals"]) for r in tests)
    order = {"supplied": 0, "replay": 1, "starts": 2, "ends": 3, "both": 4}
    display.sort(key=lambda r: (r[0], r[2], order[r[1]]))
    lines = ["# Day-20 fixed-route SOFTWARE TEST outcomes", "",
             "VERIFIED completed results. No simulation has passed an exam.",
             "Supplied rows are existing controls; other rows are new completed runs.",
             "Missing controlled cases are listed in coverage.json. Repeats are dependent.", "",
             "| Family | Case | SUMO seed | Lift events | Lifted cars | Standing s/car | Delay lower/upper s/car | Unfinished | Never entered |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for family, arm, seed, values in display:
        count = values["cars"]
        lines.append(f"| {family} | {arm} | {seed} | {values['lifts']} | {values['lifted_cars']} | "
                     f"{values['waiting_s'] / count:.3f} | {values['delay_lower_s'] / count:.3f} / "
                     f"{values['delay_upper_s'] / count:.3f} | {values['unfinished']} | {values['never_entered']} |")
    (mixture_dir / "outcomes.md").write_text("\n".join(lines) + "\n")
    for family, values in families.items():
        print(f"{family}: lifts={values['lifts']}/15; delay={values['delay_lower_mean_s']:.3f}.."
              f"{values['delay_upper_mean_s']:.3f} s; wait={values['waiting_mean_s']:.3f} s; "
              f"unfinished={values['unfinished']}/15")
    print(f"saved {len(features)} feature rows, {len(group_rows)} group rows; mixture results={len(mixture_rows)}")


if __name__ == "__main__":
    main()
