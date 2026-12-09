"""
Step 5: read all scenario results, check them, and write the tables and charts.

Inputs:  output/scenarios/<scenario>_seed<N>/metrics.json (written by simlib.parse_run)
         calibration_log.csv, calibrated.json (written by calibrate.py)
Outputs (in sim_v1_counts/):
  results_per_run.csv     one row per scenario and seed
  results_summary.csv     mean / spread over seeds, change vs baseline (A)
  person_delay.csv        delay per person for a RANGE of bus occupancies
  break_even.csv          bus occupancy at which each scenario equals the baseline
  verification.txt        automatic checks (conservation, teleports, cross-checks,
                          GEH, determinism)
  calibration_chart.png   observed vs simulated speeds, and GEH
  scenario_chart.png      scenario comparison

Measures are for the MEASURED HOUR cohort: vehicles PLANNED to start 08:00-09:00
(whatever time they actually got onto the road). Their delay includes waiting
outside the network when the entry was blocked (SUMO "departDelay"). Vehicles
that never got in, or had not finished by 12:00, are counted and reported; their
delay so far is included as a lower bound.
"""
import csv
import glob
import gzip
import hashlib
import json
import os
import re
import statistics as st
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import config as C        # noqa: E402
import data_inputs as D   # noqa: E402
import simlib             # noqa: E402

OUT = os.path.join(ROOT, "output", "scenarios")
SCEN = list(C.SCENARIOS["value"])
LABEL = {"A_baseline": "A Baseline", "B_buslane": "B Bus lane",
         "C_buslane_tsp": "C Bus lane + priority", "D_retiming": "D Signal retiming",
         "E_buslane_violation": "E Bus lane, 20% violate"}
SHORT = {"A_baseline": "A\nBaseline", "B_buslane": "B\nBus lane", "C_buslane_tsp": "C\nBus lane\n+ priority",
         "D_retiming": "D\nRetiming", "E_buslane_violation": "E\nBus lane,\n20% violate"}
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]   # categorical slots 1-5
TXT, TXT2, GRID = "#191919", "#666666", "#eeeeee"
COUNTS = D.hourly_counts()
TARGET = D.calibration_targets()
CONTEXT = D.context_speeds()
MH = C.MEASURED_HOUR["value"]
CAR_OCC = C.CAR_OCCUPANCY["value"]
MINI_OCC = C.MINIBUS_OCCUPANCY["value"]
TRUCK_OCC = C.TRUCK_OCCUPANCY["value"]
BUS_RANGE = C.BUS_OCCUPANCY_RANGE["value"]


def load_runs():
    runs = {}
    for d in sorted(glob.glob(os.path.join(OUT, "*_seed*"))):
        name = os.path.basename(d)
        mt = re.match(r"(.+)_seed(\d+)(_repeat)?$", name)
        runs[name] = (mt.group(1), int(mt.group(2)), bool(mt.group(3)),
                      json.load(open(os.path.join(d, "metrics.json"))))
    return runs


def group(m, grp, window="mh"):
    return m["groups"].get(f"{window}|{grp}", {"n": 0, "delay_s": 0.0, "n_done": 0, "insert_wait_s": 0.0})


def nonbus_person_delay_s(m, car_occ=CAR_OCC):
    """Delay of everyone NOT on a large bus (people x seconds), measured-hour cohort."""
    return (group(m, "car")["delay_s"] * car_occ + group(m, "minibus")["delay_s"] * MINI_OCC
            + (group(m, "light_truck")["delay_s"] + group(m, "heavy_truck")["delay_s"]) * TRUCK_OCC)


def nonbus_persons(m, car_occ=CAR_OCC):
    return (group(m, "car")["n"] * car_occ + group(m, "minibus")["n"] * MINI_OCC
            + (group(m, "light_truck")["n"] + group(m, "heavy_truck")["n"]) * TRUCK_OCC)


def per_run_row(scen, seed, m):
    """The table row for one run. Times in minutes, speeds in km/h."""
    car, bus = group(m, "car"), group(m, "bus")
    allg = ["car", "minibus", "bus", "light_truck", "heavy_truck"]
    n_all = sum(group(m, g)["n"] for g in allg)
    r = {"scenario": scen, "seed": seed}
    for kind in ("car", "bus"):
        for d in ("WE", "EW"):
            v = m[f"{kind}_corridor_time_min_{d}"]
            r[f"{kind}_corridor_time_min_{d}"] = None if v is None else round(v, 2)
    for d in ("WE", "EW"):
        v = m[f"seg_speed_mh_kmh_{d}"]
        r[f"car_segment_speed_kmh_{d}"] = None if v is None else round(v, 2)
    r["avg_speed_on_road_kmh"] = round(m["avg_speed_on_road_kmh_mh"] or 0, 2)
    r["car_avg_delay_min"] = round(car["delay_s"] / car["n"] / 60, 2)
    r["bus_avg_delay_min"] = round(bus["delay_s"] / bus["n"] / 60, 2)
    r["avg_wait_to_enter_min"] = round(sum(group(m, g)["insert_wait_s"] for g in allg) / n_all / 60, 2)
    r["nonbus_person_delay_h"] = round(nonbus_person_delay_s(m) / 3600, 1)
    r["bus_vehicle_delay_h"] = round(bus["delay_s"] / 3600, 2)
    for o in BUS_RANGE:
        persons = nonbus_persons(m) + bus["n"] * o
        r[f"delay_per_person_min_bus{o}"] = round((nonbus_person_delay_s(m) + bus["delay_s"] * o)
                                                  / persons / 60, 2)
    r["tc7_flow_WE_08"] = m["tc7_WE_08"]
    r["tc7_flow_EW_08"] = m["tc7_EW_08"]
    r["GEH_WE"] = round(m["geh_WE_mh"], 2)
    r["GEH_EW"] = round(m["geh_EW_mh"], 2)
    r["vehicles_finished_08_09"] = m["arrived_in_measured_hour"]
    r["cohort_vehicles"] = n_all
    r["cohort_not_inserted_by_12h"] = m["not_inserted"]["measured_hour"]
    r["cohort_unfinished_by_12h"] = m["unfinished"]["measured_hour"]
    r["all_not_inserted_by_12h"] = m["not_inserted"]["all"]
    r["all_unfinished_by_12h"] = m["unfinished"]["all"]
    r["teleports"] = m["teleports"]
    return r


UNITS = {"time_min": "minutes", "speed": "km/h", "delay_min": "minutes", "_h": "hours",
         "flow": "vehicles/hour", "GEH": "GEH", "finished": "vehicles", "cohort": "vehicles",
         "not_inserted": "vehicles", "unfinished": "vehicles", "teleports": "count",
         "wait_to_enter": "minutes", "per_person": "minutes"}


def unit(metric):
    for k, u in UNITS.items():
        if k in metric:
            return u
    return ""


def main():
    runs = load_runs()
    rows = [per_run_row(s, seed, m) for _, (s, seed, rep, m) in runs.items() if not rep]
    rows.sort(key=lambda r: (SCEN.index(r["scenario"]), r["seed"]))
    with open(os.path.join(ROOT, "results_per_run.csv"), "w", newline="") as fh:
        fh.write("# SYNTHETIC geometry, 2012 counts. Measured hour 08:00-09:00 (vehicles planned to "
                 "start then). Corridor = whole 4.52 km road end to end, including waiting to enter.\n")
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # ---------------- summary over seeds ----------------
    metrics = [k for k in rows[0] if k not in ("scenario", "seed")]
    by = {s: {r["seed"]: r for r in rows if r["scenario"] == s} for s in SCEN}
    summary = []
    for mtr in metrics:
        for s in SCEN:
            vals = [r[mtr] for r in by[s].values() if r[mtr] is not None]
            if not vals:
                continue
            rec = {"metric": mtr, "unit": unit(mtr), "scenario": s, "mean": round(st.mean(vals), 2),
                   "sd": round(st.stdev(vals), 2) if len(vals) > 1 else 0,
                   "min": min(vals), "max": max(vals), "n_seeds": len(vals)}
            base = [by["A_baseline"][sd][mtr] for sd in by[s] if by["A_baseline"][sd][mtr] is not None]
            bmean = st.mean(base) if base else None
            rec["change_vs_A_pct"] = (round((rec["mean"] - bmean) / bmean * 100, 1)
                                      if bmean else "")
            # paired: same seed = same traffic, so compare seed by seed
            diffs = [by[s][sd][mtr] - by["A_baseline"][sd][mtr] for sd in by[s]
                     if by[s][sd][mtr] is not None and by["A_baseline"][sd][mtr] is not None]
            rec["paired_diff_vs_A_min"] = round(min(diffs), 2) if diffs else ""
            rec["paired_diff_vs_A_max"] = round(max(diffs), 2) if diffs else ""
            summary.append(rec)
    with open(os.path.join(ROOT, "results_summary.csv"), "w", newline="") as fh:
        fh.write("# SYNTHETIC geometry + 2012 counts. Mean/sd/min/max over seeds 1-5. "
                 "paired_diff = this scenario minus baseline A with the SAME seed (same traffic): "
                 "if min and max have the same sign, every seed agrees on the direction.\n")
        fh.write(f"# Person measures: {CAR_OCC} people/car, {MINI_OCC}/minibus, {TRUCK_OCC}/truck "
                 f"(ASSUMPTIONS); bus occupancy shown as a range because it was never surveyed.\n")
        w = csv.DictWriter(fh, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)

    # ---------------- person delay range and break-even ----------------
    pd_rows, be_rows = [], []
    for s in SCEN:
        for o in BUS_RANGE:
            vals = [r[f"delay_per_person_min_bus{o}"] for r in by[s].values()]
            pd_rows.append({"scenario": s, "bus_occupancy": o, "car_occupancy": CAR_OCC,
                            "delay_per_person_min_mean": round(st.mean(vals), 2),
                            "min_over_seeds": min(vals), "max_over_seeds": max(vals)})
    for s in SCEN[1:]:
        for co in C.CAR_OCCUPANCY_RANGE["value"]:
            per_seed = []
            for sd, m_a in ((sd, _m(runs, "A_baseline", sd)) for sd in by[s]):
                m_x = _m(runs, s, sd)
                dn = (nonbus_person_delay_s(m_x, co) - nonbus_person_delay_s(m_a, co)) / 3600
                db = (group(m_a, "bus")["delay_s"] - group(m_x, "bus")["delay_s"]) / 3600
                per_seed.append((dn, db))
            dn = st.mean(x[0] for x in per_seed)
            db = st.mean(x[1] for x in per_seed)
            be, text = break_even(dn, db)
            seed_be = [break_even(a, b)[0] for a, b in per_seed]
            seed_be = [x for x in seed_be if isinstance(x, (int, float))]
            be_rows.append({"scenario": s, "car_occupancy": co,
                            "extra_nonbus_person_hours": round(dn, 1),
                            "bus_vehicle_hours_saved": round(db, 2),
                            "break_even_bus_occupancy": be if not isinstance(be, float) else round(be, 1),
                            "break_even_range_over_seeds": (f"{min(seed_be):.0f}-{max(seed_be):.0f}"
                                                            if len(seed_be) == len(per_seed) else "see text"),
                            "meaning": text})
    with open(os.path.join(ROOT, "person_delay.csv"), "w", newline="") as fh:
        fh.write("# Average delay per person (minutes), measured-hour cohort, for different numbers of "
                 "people per large bus (never surveyed).\n")
        w = csv.DictWriter(fh, fieldnames=list(pd_rows[0]))
        w.writeheader()
        w.writerows(pd_rows)
    with open(os.path.join(ROOT, "break_even.csv"), "w", newline="") as fh:
        fh.write("# Break-even bus occupancy: people per large bus at which the scenario has the SAME "
                 "total person delay as baseline A. Above it the scenario is better (if buses gain).\n")
        w = csv.DictWriter(fh, fieldnames=list(be_rows[0]))
        w.writeheader()
        w.writerows(be_rows)

    verification(runs, rows)
    calibration_chart()
    scenario_chart(by, pd_rows)
    for r in summary:
        if r["metric"] in ("car_corridor_time_min_WE", "car_corridor_time_min_EW", "bus_corridor_time_min_WE",
                           "bus_corridor_time_min_EW", "car_avg_delay_min", "bus_avg_delay_min"):
            print(r)
    for r in be_rows:
        print(r)


def _m(runs, scen, seed):
    return runs[f"{scen}_seed{seed}"][3]


def break_even(dn, db):
    """Scenario X has lower total person delay than A when dn < occupancy x db.

    dn = extra person-hours of delay for everyone not on a large bus (X minus A)
    db = bus vehicle-hours of delay SAVED (A minus X)
    """
    if abs(db) < 1e-6 and abs(dn) < 1e-6:
        return "same", "no difference from A"
    if db > 0 and dn > 0:
        return dn / db, f"better than A if a bus carries more than {dn / db:.0f} people"
    if db > 0 and dn <= 0:
        return "any", "better than A for every occupancy (non-bus users and buses both gain)"
    if db <= 0 and dn >= 0:
        return "never", "worse than A for every occupancy (buses do not gain, others lose)"
    # db < 0 (buses lose) and dn < 0 (others gain)
    return dn / db, f"better than A only if a bus carries fewer than {dn / db:.0f} people"


# =============================================================================
def verification(runs, rows):
    lines = ["Automatic checks (written by scripts/analyze.py)", "",
             "1. VEHICLE CONSERVATION per run (every planned vehicle is accounted for).",
             "   planned = loaded;  loaded = inserted + still waiting to enter at 12:00;",
             "   inserted = arrived + still driving at 12:00;  tripinfo rows = inserted.", ""]
    all_ok = True
    for name, (s, seed, rep, m) in runs.items():
        ok = (m["planned"] == m["loaded"] and m["loaded"] == m["inserted"] + m["waiting_at_end"]
              and m["inserted"] == m["arrived"] + m["running_at_end"]
              and m["tripinfo_rows"] == m["inserted"])
        clean = m["errors_in_log"] == 0
        all_ok &= ok and clean
        lines.append(f"{name}: planned={m['planned']} loaded={m['loaded']} inserted={m['inserted']} "
                     f"waiting_to_enter_at_end={m['waiting_at_end']} arrived={m['arrived']} "
                     f"still_driving_at_end={m['running_at_end']} tripinfo_rows={m['tripinfo_rows']} "
                     f"teleports={m['teleports']} (jam {m['teleports_jam']}) collisions={m['collisions']} "
                     f"errors={m['errors_in_log']} warnings={m['warnings_in_log']} last_arrival="
                     f"{_clock(m['last_arrival_s'])} -> {'PASS' if ok else 'CHECK'}"
                     f"{'' if clean else ' (ERRORS in log!)'}")
    n_coll = sum(m["collisions"] for (_, _, _, m) in runs.values())
    lines += ["", f"   Overall conservation and error check: {'PASS' if all_ok else 'SEE CHECK LINES'}",
              f"   SUMO-detected collisions over all runs: {n_coll} (SUMO's car-following model is "
              "collision-free on lanes; rare collisions happen inside junctions or during lane "
              "changes and SUMO resolves them by removing/teleporting the vehicle - not a "
              "bookkeeping error, but reported for completeness).", "",
              "2. TELEPORTS. SUMO removes a vehicle that has been stuck for 300 s and puts it",
              "   further along ('teleport'). Few teleports = no gridlock. Totals per scenario:"]
    for s in SCEN:
        t = [m["teleports"] for (sc, _, rep, m) in runs.values() if sc == s and not rep]
        n = [m["inserted"] for (sc, _, rep, m) in runs.values() if sc == s and not rep]
        lines.append(f"   {s}: {sum(t)} teleports in {len(t)} runs ({sum(t) / sum(n) * 100:.3f}% of vehicles)")
    lines += ["", "3. CROSS-CHECK of our averages (from tripinfo, arrived vehicles) against SUMO's own",
              "   statistics.xml. MATCH if within 1 s and counts are equal.", ""]
    for name, (s, seed, rep, m) in runs.items():
        diffs = [abs(m["ours_avg_duration_s"] - m["sumo_stat_duration_s"]),
                 abs(m["ours_avg_departDelay_s"] - m["sumo_stat_departDelay_s"]),
                 abs(m["ours_avg_timeLoss_s"] - m["sumo_stat_timeLoss_s"])]
        good = max(diffs) < 1.0 and m["sumo_stat_count"] == m["arrived"]
        lines.append(f"{name}: duration {m['ours_avg_duration_s']:.1f} vs {m['sumo_stat_duration_s']:.1f} s; "
                     f"wait-to-enter {m['ours_avg_departDelay_s']:.1f} vs {m['sumo_stat_departDelay_s']:.1f} s; "
                     f"timeLoss {m['ours_avg_timeLoss_s']:.1f} vs {m['sumo_stat_timeLoss_s']:.1f} s; "
                     f"count {m['arrived']} vs {m['sumo_stat_count']} -> {'MATCH' if good else 'MISMATCH'}")
    lines += ["", "4. GEH at the virtual TC-7 detector, 08:00-09:00 (count: "
              f"W-E {COUNTS['WE'][MH]}, E-W {COUNTS['EW'][MH]} vehicles). GEH < 5 = acceptable.", ""]
    for r in rows:
        lines.append(f"{r['scenario']} seed {r['seed']}: W-E {r['tc7_flow_WE_08']} (GEH {r['GEH_WE']:.1f}), "
                     f"E-W {r['tc7_flow_EW_08']} (GEH {r['GEH_EW']:.1f}) -> "
                     f"{'OK' if max(r['GEH_WE'], r['GEH_EW']) < 5 else 'ABOVE 5'}")
    lines += ["", "5. DETERMINISM: baseline A, seed 1, run twice."]
    first = C.SCENARIO_SEEDS["value"][0]
    a = os.path.join(OUT, f"A_baseline_seed{first}")
    b = a + "_repeat"
    if os.path.isdir(b):
        h1, h2 = _hash_trip(a), _hash_trip(b)
        ma = {k: v for k, v in runs[f"A_baseline_seed{first}"][3].items() if k != "runtime_s"}
        mb = {k: v for k, v in runs[f"A_baseline_seed{first}_repeat"][3].items() if k != "runtime_s"}
        lines.append(f"   tripinfo content hash: {h1[:16]} vs {h2[:16]} -> {'IDENTICAL' if h1 == h2 else 'DIFFERENT'}")
        lines.append(f"   all computed measures: {'IDENTICAL' if ma == mb else 'DIFFERENT'}")
    cal = json.load(open(os.path.join(ROOT, "calibrated.json")))
    br = cal["best_row"]
    lines += ["", "6. CALIBRATION (from calibration_log.csv; seeds " + br["seeds"] + ")",
              f"   chosen: main green share {cal['main_green_share']}, cycle {cal['cycle_s']} s, "
              f"tau {cal['tau_s']} s ({cal['selection_note']})",
              f"   W-E (Sapporo->Narni): observed {br['observed_speed_kmh_WE']} km/h, simulated "
              f"{br['sim_speed_kmh_WE']} km/h ({br['error_pct_WE']:+.0f}%)",
              f"   E-W (Narni->Sapporo): observed {br['observed_speed_kmh_EW']} km/h, simulated "
              f"{br['sim_speed_kmh_EW']} km/h ({br['error_pct_EW']:+.0f}%)",
              f"   TC-7 GEH: W-E {br['GEH_WE']}, E-W {br['GEH_EW']}"]
    with open(os.path.join(ROOT, "verification.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[-12:]))


def _hash_trip(d):
    # Hash only the data rows (<tripinfo ...> and their children). The header
    # comment at the top contains a timestamp and the run's own folder name,
    # which naturally differ between two runs and say nothing about results.
    h = hashlib.sha256()
    in_header = True
    with gzip.open(os.path.join(d, "tripinfo.xml.gz"), "rb") as fh:
        for line in fh:
            if in_header:
                if b"-->" in line:
                    in_header = False
                continue
            h.update(line)
    return h.hexdigest()


def _clock(s):
    s = int(s)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}"


# =============================================================================
def _style(ax):
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color("#cccccc")
    ax.tick_params(colors=TXT2)
    ax.yaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)


CAPTION = ("SYNTHETIC straight road (real map not available). OBSERVED inputs: 2012 TC-7 hourly counts and "
           "vehicle mix, IS-3 turning proportions, 2012 travel-time survey. ASSUMED: geometry, signal "
           "plans, bus stops/dwell, driver behaviour, occupancies.")


def calibration_chart():
    cal = json.load(open(os.path.join(ROOT, "calibrated.json")))
    br = cal["best_row"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), gridspec_kw={"width_ratios": [1.4, 1]})
    ax = axes[0]
    names = {"WE": "Eastbound\n(Sapporo -> Narni)", "EW": "Westbound\n(Narni -> Sapporo)"}
    for i, d in enumerate(("WE", "EW")):
        obs = TARGET[d]["speed_kmh"]
        lo, hi = TARGET[d]["rounding_range_kmh"]
        sim = br[f"sim_speed_kmh_{d}"]
        ax.bar(i - 0.17, obs, 0.32, color="#257de0", edgecolor="white", linewidth=2,
               label="Observed 2012 survey (morning)" if i == 0 else None)
        ax.errorbar(i - 0.17, obs, yerr=[[obs - lo], [hi - obs]], fmt="none", ecolor=TXT2, capsize=5)
        ax.bar(i + 0.17, sim, 0.32, color="#f47230", edgecolor="white", linewidth=2,
               label="Model, calibrated (09:00-10:00)" if i == 0 else None)
        seeds = [float(x) for x in br[f"sim_speed_kmh_{d}_per_seed"].split() if x != "NA"]
        ax.scatter([i + 0.17] * len(seeds), seeds, color=TXT, s=16, zorder=3,
                   label="Model, each seed" if i == 0 else None)
        ax.text(i - 0.17, hi + 0.8, f"{obs:.1f}\n(n={TARGET[d]['n_runs']} run{'s' if TARGET[d]['n_runs'] > 1 else ''})",
                ha="center", va="bottom", color=TXT, fontsize=9)
        ax.text(i + 0.17, max([sim] + seeds) + 0.8, f"{sim:.1f}", ha="center", va="bottom", color=TXT, fontsize=9)
        ax.plot([i - 0.4, i + 0.4], [CONTEXT[d]] * 2, color=TXT2, linestyle=":", linewidth=1.5,
                label="2007 Peace Ave average (context only)" if i == 0 else None)
    ax.set_xticks([0, 1], [names["WE"], names["EW"]])
    ax.set_ylabel("Car speed on the ~1.2 km segment (km/h)", color=TXT2)
    ax.set_title("Speeds: observed vs model (whisker = rounding range of the survey value)",
                 fontsize=10, loc="left", color=TXT)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.set_ylim(0, max(45, ax.get_ylim()[1] * 1.15))
    _style(ax)
    ax = axes[1]
    for i, d in enumerate(("WE", "EW")):
        g = br[f"GEH_{d}"]
        ax.bar(i, g, 0.5, color="#00b894", edgecolor="white", linewidth=2)
        # label inside the bar so it never collides with the limit line
        ax.text(i, g / 2, f"GEH {g:.1f}\n{br[f'tc7_sim_{d}']} vs {br[f'tc7_count_{d}']}",
                ha="center", va="center", fontsize=9, color="white")
    ax.axhline(5, color="#ec4647", linewidth=1.5)
    ax.text(1.45, 5.1, "acceptance limit 5", ha="right", va="bottom", fontsize=8, color=TXT2)
    ax.set_xticks([0, 1], ["Eastbound", "Westbound"])
    ax.set_ylabel("GEH (no unit)", color=TXT2)
    ax.set_ylim(0, max(7, ax.get_ylim()[1] * 1.3))
    ax.set_title("Flow at virtual TC-7 detector, 08-09 (model vs 2012 count, veh/h)",
                 fontsize=10, loc="left", color=TXT)
    _style(ax)
    fig.suptitle(f"Calibration: green share {cal['main_green_share']}, cycle {cal['cycle_s']} s, "
                 f"tau {cal['tau_s']} s "
                 f"(best speed fit among the {cal['n_combinations_geh_ok']} of {cal['n_combinations']} "
                 f"combinations that pass GEH < 5)",
                 fontsize=12, x=0.01, ha="left", color=TXT)
    fig.text(0.01, 0.01, CAPTION, fontsize=7.5, color=TXT2, wrap=True)
    fig.tight_layout(rect=(0, 0.06, 1, 0.94))
    fig.savefig(os.path.join(ROOT, "calibration_chart.png"), dpi=130)
    plt.close(fig)


def scenario_chart(by, pd_rows):
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.4))
    x = range(len(SCEN))
    for ax, kind, title in ((axes[0], "car", "Car trip along the whole road (4.5 km)"),
                            (axes[1], "bus", "Bus trip along the whole road (4.5 km, 6 stops)")):
        w = 0.38
        for k, d in enumerate(("WE", "EW")):
            means, lo, hi = [], [], []
            for s in SCEN:
                v = [r[f"{kind}_corridor_time_min_{d}"] for r in by[s].values()
                     if r[f"{kind}_corridor_time_min_{d}"] is not None]
                means.append(st.mean(v))
                lo.append(st.mean(v) - min(v))
                hi.append(max(v) - st.mean(v))
            xs = [i + (k - 0.5) * w for i in x]
            ax.bar(xs, means, w * 0.95, color=COLORS, edgecolor="white", linewidth=2,
                   hatch=None if d == "WE" else "///", alpha=1.0 if d == "WE" else 0.75)
            ax.errorbar(xs, means, yerr=[lo, hi], fmt="none", ecolor=TXT2, capsize=3)
            for xx, mm, h in zip(xs, means, hi):
                ax.text(xx, mm + h + 0.3, f"{mm:.0f}", ha="center", va="bottom", fontsize=8, color=TXT)
        ax.set_xticks(list(x), [SHORT[s] for s in SCEN], fontsize=8)
        ax.set_ylabel("minutes, incl. waiting to enter", color=TXT2)
        ax.set_title(title + "\nsolid = eastbound, hatched = westbound; whisker = min-max of 5 seeds",
                     fontsize=9.5, loc="left", color=TXT)
        _style(ax)
    ax = axes[2]
    for i, s in enumerate(SCEN):
        ys = [r["delay_per_person_min_mean"] for r in pd_rows if r["scenario"] == s]
        ax.plot(BUS_RANGE, ys, color=COLORS[i], linewidth=2, marker="o", markersize=5, label=LABEL[s])
    ax.set_xlabel("people per large bus (ASSUMED range; never surveyed)", color=TXT2)
    ax.set_ylabel("average delay per person (minutes)", color=TXT2)
    ax.set_title(f"Delay per person, all travellers in the 08-09 cohort\n({CAR_OCC} per car, "
                 f"{MINI_OCC} per minibus assumed)", fontsize=9.5, loc="left", color=TXT)
    ax.legend(frameon=False, fontsize=8)
    _style(ax)
    fig.suptitle("Scenarios on the SYNTHETIC Peace-Avenue-like road, 2012 morning counts (means of 5 seeds)",
                 fontsize=12, x=0.01, ha="left", color=TXT)
    fig.text(0.01, 0.01, CAPTION, fontsize=7.5, color=TXT2)
    fig.tight_layout(rect=(0, 0.05, 1, 0.94))
    fig.savefig(os.path.join(ROOT, "scenario_chart.png"), dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
