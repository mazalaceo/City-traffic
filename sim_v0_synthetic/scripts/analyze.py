"""
Step 5 + 6: read SUMO's output files, check them, and summarise.

Produces (in the ub_sim folder):
  results_per_run.csv      - one row per (scenario, seed)
  results_summary.csv      - mean / spread over seeds, baseline vs bus lane
  intersection_delay.csv   - time lost by vehicles approaching each traffic light (baseline vs bus lane)
  comparison_chart.png     - bar chart baseline vs bus lane
  verification.txt         - the automatic checks and whether they passed

People-per-vehicle numbers below are ASSUMPTIONS (used only for the
"person delay" metric). Replace them with real occupancy surveys.
"""
import csv
import glob
import os
import re
import statistics as st
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "output")
CAR_OCC = 1.5    # ASSUMPTION: people per car
BUS_OCC = 50     # ASSUMPTION: people per bus in the morning peak
SCEN_LABEL = {"baseline": "Baseline (today's layout)", "buslane": "Bus lane (right lane bus-only)"}

checks = []
rows = []
edge_tl = {}   # (scen, seed) -> {edge_id: timeLoss seconds}

for d in sorted(glob.glob(os.path.join(OUT, "*_seed*"))):
    name = os.path.basename(d)
    scen, seed = re.match(r"(\w+)_seed(\d+)", name).groups()
    seed = int(seed)

    trips = ET.parse(os.path.join(d, "tripinfo.xml")).getroot().findall("tripinfo")
    stats = ET.parse(os.path.join(d, "statistics.xml")).getroot()
    veh = stats.find("vehicles").attrib
    tele = stats.find("teleports").attrib
    summ = ET.parse(os.path.join(d, "summary.xml")).getroot().findall("step")
    last = summ[-1].attrib
    log = open(os.path.join(d, "log.txt")).read()

    loaded, inserted = int(veh["loaded"]), int(veh["inserted"])
    running, waiting = int(veh["running"]), int(veh["waiting"])
    arrived = int(last["arrived"])
    errors = len(re.findall(r"^Error", log, re.M))
    ok = (loaded == inserted == arrived == len(trips) and running == 0 and waiting == 0
          and errors == 0 and int(tele["total"]) == 0)
    checks.append(f"{name}: loaded={loaded} inserted={inserted} arrived={arrived} "
                  f"tripinfo_rows={len(trips)} still_running={running} teleports={tele['total']} "
                  f"errors_in_log={errors} sim_ended_at={last['time']}s -> {'PASS' if ok else 'CHECK'}")

    cars = [t.attrib for t in trips if t.get("vType") == "car"]
    buses = [t.attrib for t in trips if t.get("vType") == "bus"]
    f = lambda L, k: sum(float(x[k]) for x in L) / len(L)
    dist = sum(float(t["routeLength"]) for t in cars + buses)
    dur = sum(float(t["duration"]) for t in cars + buses)
    car_people_delay = sum(float(t["timeLoss"]) for t in cars) * CAR_OCC
    bus_people_delay = sum(float(t["timeLoss"]) for t in buses) * BUS_OCC
    people = len(cars) * CAR_OCC + len(buses) * BUS_OCC
    rows.append({
        "scenario": scen, "seed": seed,
        "vehicles_arrived": len(trips), "cars": len(cars), "buses": len(buses),
        "avg_speed_all_kmh": round(dist / dur * 3.6, 2),
        "car_avg_travel_time_min": round(f(cars, "duration") / 60, 2),
        "car_avg_waiting_time_min": round(f(cars, "waitingTime") / 60, 2),
        "car_avg_time_loss_min": round(f(cars, "timeLoss") / 60, 2),
        "bus_avg_travel_time_min": round(f(buses, "duration") / 60, 2),
        "bus_avg_waiting_time_min": round(f(buses, "waitingTime") / 60, 2),
        "bus_avg_time_loss_min": round(f(buses, "timeLoss") / 60, 2),
        "avg_delay_per_person_min": round((car_people_delay + bus_people_delay) / people / 60, 2),
        "total_person_delay_hours": round((car_people_delay + bus_people_delay) / 3600, 1),
    })

    tl = {}
    for e in ET.parse(os.path.join(d, "edgedata.xml")).getroot().iter("edge"):
        tl[e.get("id")] = float(e.get("timeLoss", 0))
    edge_tl[(scen, seed)] = tl

rows.sort(key=lambda r: (r["scenario"], r["seed"]))
metrics = [k for k in rows[0] if k not in ("scenario", "seed")]
with open(os.path.join(ROOT, "results_per_run.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

# ---- summary: mean, standard deviation, min, max over seeds ----
summary = []
for m in metrics:
    rec = {"metric": m}
    for scen in ("baseline", "buslane"):
        v = [r[m] for r in rows if r["scenario"] == scen]
        rec[f"{scen}_mean"] = round(st.mean(v), 2)
        rec[f"{scen}_sd"] = round(st.stdev(v), 2) if len(v) > 1 else 0
        rec[f"{scen}_min"] = min(v)
        rec[f"{scen}_max"] = max(v)
        rec["n_seeds"] = len(v)
    b, s = rec["baseline_mean"], rec["buslane_mean"]
    rec["change_pct"] = round((s - b) / b * 100, 1) if b else ""
    summary.append(rec)
with open(os.path.join(ROOT, "results_summary.csv"), "w", newline="") as fh:
    fields = ["metric", "baseline_mean", "baseline_sd", "baseline_min", "baseline_max",
              "buslane_mean", "buslane_sd", "buslane_min", "buslane_max", "change_pct", "n_seeds"]
    fh.write("# SYNTHETIC corridor + ASSUMED demand. Proof of method only, not a model of the real Peace Avenue.\n")
    fh.write(f"# Person metrics assume {CAR_OCC} people/car and {BUS_OCC} people/bus (ASSUMPTIONS).\n")
    w = csv.DictWriter(fh, fieldnames=fields)
    w.writeheader()
    w.writerows(summary)

# ---- per-intersection delay: time lost on all roads entering each light ----
junctions = [f"J{i}" for i in range(1, 15)]
irows = []
for j in junctions:
    rec = {"intersection": j}
    for scen in ("baseline", "buslane"):
        vals = []
        for (sc, seed), tl in edge_tl.items():
            if sc != scen:
                continue
            vals.append(sum(v for e, v in tl.items() if e.endswith("_" + j)) / 3600)
        rec[f"{scen}_vehicle_hours_lost"] = round(st.mean(vals), 1)
    irows.append(rec)
with open(os.path.join(ROOT, "intersection_delay.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(irows[0]))
    w.writeheader()
    w.writerows(irows)
worst = max(irows, key=lambda r: r["baseline_vehicle_hours_lost"])

# ---- cross-check: our averages vs SUMO's own statistics.xml ----
for scen in ("baseline", "buslane"):
    for r in [x for x in rows if x["scenario"] == scen]:
        s = ET.parse(os.path.join(OUT, f"{scen}_seed{r['seed']}", "statistics.xml")).getroot()
        sumo_dur = float(s.find("vehicleTripStatistics").get("duration"))
        sumo_cnt = int(s.find("vehicleTripStatistics").get("count"))
        ours = (r["car_avg_travel_time_min"] * r["cars"] + r["bus_avg_travel_time_min"] * r["buses"]) * 60 / r["vehicles_arrived"]
        good = abs(ours - sumo_dur) < 1.0 and sumo_cnt == r["vehicles_arrived"]
        checks.append(f"{scen} seed {r['seed']}: avg travel time from tripinfo={ours:.1f}s vs "
                      f"SUMO statistics={sumo_dur:.1f}s, count {r['vehicles_arrived']} vs {sumo_cnt} "
                      f"-> {'MATCH' if good else 'MISMATCH'}")
with open(os.path.join(ROOT, "verification.txt"), "w") as fh:
    fh.write("Automatic checks (written by scripts/analyze.py)\n\n" + "\n".join(checks) + "\n")
    fh.write(f"\nWorst intersection in baseline: {worst['intersection']} "
             f"({worst['baseline_vehicle_hours_lost']} vehicle-hours lost per run)\n")

# ---- chart: 4 small panels, one measure each (no shared/dual axis) ----
BLUE, ORANGE = "#257de0", "#f47230"
TXT, TXT2 = "#191919", "#666666"
panels = [("car_avg_travel_time_min", "Car: average trip time", "minutes"),
          ("bus_avg_travel_time_min", "Bus: average trip time (incl. 20 s per stop)", "minutes"),
          ("avg_delay_per_person_min", "Average delay per PERSON*", "minutes"),
          ("avg_speed_all_kmh", "Average speed, all vehicles", "km/h")]
fig, axes = plt.subplots(1, 4, figsize=(15, 4.8))
fig.patch.set_facecolor("white")
for ax, (m, title, unit) in zip(axes, panels):
    rec = next(x for x in summary if x["metric"] == m)
    means = [rec["baseline_mean"], rec["buslane_mean"]]
    lo = [means[0] - rec["baseline_min"], means[1] - rec["buslane_min"]]
    hi = [rec["baseline_max"] - means[0], rec["buslane_max"] - means[1]]
    bars = ax.bar([0, 1], means, width=0.55, color=[BLUE, ORANGE], edgecolor="white", linewidth=2)
    ax.errorbar([0, 1], means, yerr=[lo, hi], fmt="none", ecolor=TXT2, elinewidth=1.2, capsize=5)
    for x, v in zip([0, 1], means):
        ax.text(x, v + max(hi) + max(means) * 0.02, f"{v:.1f}", ha="center", va="bottom", color=TXT, fontsize=11)
    ax.set_xticks([0, 1], ["Baseline", "Bus lane"], color=TXT)
    ax.set_title(title, fontsize=10.5, color=TXT, loc="left")
    ax.set_ylabel(unit, color=TXT2)
    ax.set_ylim(0, max(means) * 1.25)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#cccccc")
    ax.tick_params(colors=TXT2)
    ax.yaxis.grid(True, color="#eeeeee")
    ax.set_axisbelow(True)
fig.suptitle("SYNTHETIC Peace-Avenue-style corridor, 1-hour morning peak - baseline vs bus lane "
             f"(mean of {rows and len([r for r in rows if r['scenario']=='baseline'])} random seeds; whiskers = min-max)",
             fontsize=12, color=TXT, x=0.01, ha="left")
fig.text(0.01, 0.01, f"All demand numbers are ASSUMPTIONS, not real counts. *Person delay assumes {CAR_OCC} people per car "
         f"and {BUS_OCC} per bus. Proof of method only - not a model of the real Peace Avenue.",
         fontsize=9, color=TXT2)
fig.tight_layout(rect=(0, 0.05, 1, 0.93))
fig.savefig(os.path.join(ROOT, "comparison_chart.png"), dpi=130)

print("\n".join(checks))
print("Worst intersection (baseline):", worst)
for rec in summary:
    print(rec)
