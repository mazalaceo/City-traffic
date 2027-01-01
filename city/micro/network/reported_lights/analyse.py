"""Summarise completed SOFTWARE TESTS without treating learning days as independent."""

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from common import HERE, PROGRAMS, write_json

FAMILIES = ("N_s42", "N_s7", "D_s42", "D_s7")
CASES = ("baseline",) + PROGRAMS


def table(path, rows, fields):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def ratio(a, b):
    return a / b if b > 0 else 1 if a == 0 else None


def compare(base, new):
    b, n = base["metrics"]["city"], new["metrics"]["city"]
    local_stop_base, local_stop_new = len(base["probe"]["standing_local"]), len(new["probe"]["standing_local"])
    local_base, local_new = len(base["local_lifts"]), len(new["local_lifts"])
    new_lanes = sorted(set(new["probe"]["standing_by_lane"]) - set(base["probe"]["standing_by_lane"]))
    services = {a: ratio(new["probe"]["main_service"].get(a, 0), count)
                for a, count in base["probe"]["main_service"].items()}
    through_ratio = min(services.values(), default=None)
    lower_ratio = ratio(n["delay_lower_s"], b["delay_lower_s"])
    bound_lo = ratio(n["delay_lower_s"], b["delay_upper_s"])
    bound_hi = ratio(n["delay_upper_s"], b["delay_lower_s"])
    local_ok = (local_new < local_base if local_base else local_new == 0)
    stop_ok = (local_stop_new < local_stop_base if local_stop_base else local_stop_new == 0)
    base_collisions = [e for e in base["local_lifts"] if "collision" in e.get("reason", "")]
    new_collisions = [e for e in new["local_lifts"] if "collision" in e.get("reason", "")]
    new_collision_lanes = {e["lane"] for e in new_collisions} - {e["lane"] for e in base_collisions}
    collision_ok = (len(new["probe"]["collision_cars"]) <= len(base["probe"]["collision_cars"])
                    and len(new_collisions) <= len(base_collisions) and not new_collision_lanes)
    fails = []
    for key, ok in (("local_lifts", local_ok), ("local_stand300", stop_ok),
                    ("new_long_stop_lanes", not new_lanes), ("collisions", collision_ok),
                    ("unfinished", n["unfinished"] <= b["unfinished"]),
                    ("main_service", through_ratio is not None and through_ratio >= .95),
                    ("observed_city_delay", lower_ratio is not None and lower_ratio <= 1.25)):
        if not ok:
            fails.append(key)
    return dict(scope=new["scope"], family=new["family"], day=new["day"], case=new["case"],
                local_lifts_base=local_base, local_lifts_new=local_new, local_lifts_improve=local_ok,
                stand300_base=local_stop_base, stand300_new=local_stop_new, stand300_improves=stop_ok,
                nearby_lifts_base=len(base["nearby_lifts"]), nearby_lifts_new=len(new["nearby_lifts"]),
                nearby_stand_base=len(base["probe"]["standing_nearby"]), nearby_stand_new=len(new["probe"]["standing_nearby"]),
                unfinished_base=b["unfinished"], unfinished_new=n["unfinished"],
                observed_delay_ratio=lower_ratio, delay_ratio_lower=bound_lo, delay_ratio_upper=bound_hi,
                min_main_service_ratio=through_ratio, new_long_stop_lanes=";".join(new_lanes),
                failed_screens=";".join(fails), diagnostic_screen="REJECT" if fails else "not rejected; acceptance unavailable")


def main():
    files = sorted((HERE / "evidence/runs").glob("*.json"))
    results = [json.loads(p.read_text()) for p in files]
    safety_names = ("baseline",) + PROGRAMS + tuple(p + "_west_right" for p in PROGRAMS)
    smoke_passes = proof_count = 0
    for name in safety_names:
        path = HERE / "evidence" / ("smoke_" + name + ".json")
        if path.exists():
            saved = json.loads(path.read_text())
            smoke_passes += bool(saved.get("passed") and saved.get("finished") == 17)
        path = HERE / "evidence" / (name + "_proof.json")
        if name != "baseline" and path.exists():
            proof_count += bool(json.loads(path.read_text()).get("byte_proof_passed"))
    measures = []
    for r in results:
        row = {k: r[k] for k in ("scope", "family", "day", "case", "seed", "scheduled", "crossing_cohort", "elapsed_s")}
        row.update(lifts=r["lifts"], local_lifts=len(r["local_lifts"]), nearby_lifts=len(r["nearby_lifts"]),
                   stand300_local=len(r["probe"]["standing_local"]), stand300_nearby=len(r["probe"]["standing_nearby"]),
                   stand300_internal=len(r["probe"]["standing_internal"]), collision_cars=len(r["probe"]["collision_cars"]),
                   main_demand=json.dumps(r["main_demand"], sort_keys=True),
                   main_service=json.dumps(r["probe"]["main_service"], sort_keys=True))
        for group in ("city", "crossing"):
            for key in ("cars", "unfinished", "never_entered", "lifted", "censored", "delay_lower_s", "delay_upper_s", "eventual_delay_upper", "unfinished_share", "lifted_share"):
                row[group + "_" + key] = r["metrics"][group].get(key)
        measures.append(row)
    table(HERE / "evidence/measures.csv", measures, list(measures[0]) if measures else ["scope", "family", "day", "case"])
    boundary_rows = []
    mornings = sorted({(r["family"], r["day"]) for r in results if r["scope"] == "cut"})
    for family, day in mornings:
        path = HERE / "work/cuts" / f"{family}_{day:03}.rou.json"
        saved = json.loads(path.read_text())
        boundary_rows.append(dict(family=family, day=day, kept_visits=saved["visits"],
                                  single_edge_fragments_excluded=saved["single_edge_visits"],
                                  unreached_boundaries=saved["unreached_boundaries"], status=saved["status"]))
    table(HERE / "evidence/cut_boundaries.csv", boundary_rows,
          list(boundary_rows[0]) if boundary_rows else ["family", "day", "status"])
    by_key = {(r["scope"], r["family"], r["day"], r["case"]): r for r in results}
    coverage, comparisons = [], []
    for scope in ("cut", "city"):
        for family in FAMILIES:
            for day in range(16, 21):
                for case in CASES:
                    key = scope, family, day, case
                    r = by_key.get(key)
                    status = "complete" if r else "MISSING"
                    if r and r.get("validation_passed") is False:
                        status = "FAILED baseline validation"
                    coverage.append(dict(scope=scope, family=family, day=day, case=case, status=status))
                    base = by_key.get((scope, family, day, "baseline"))
                    if r and base and case != "baseline" and (scope != "city" or base.get("validation_passed") is True):
                        comparisons.append(compare(base, r))
    table(HERE / "evidence/coverage.csv", coverage, ["scope", "family", "day", "case", "status"])
    fields = list(comparisons[0]) if comparisons else ["scope", "family", "day", "case"]
    table(HERE / "evidence/comparisons.csv", comparisons, fields)
    complete_groups = {}
    for scope in ("cut", "city"):
        complete_groups[scope] = sum(all((scope, f, d, c) in by_key for c in CASES)
                                     and (scope != "city" or by_key[(scope, f, d, "baseline")].get("validation_passed") is True)
                                     for f in FAMILIES for d in range(16, 21))
    reproduced = sum(bool(r["local_lifts"] or r["probe"]["standing_local"]) for r in results
                     if r["scope"] == "cut" and r["case"] == "baseline" and r["family"].startswith("N"))
    full_city = all(r["status"] == "complete" for r in coverage if r["scope"] == "city")
    summary = dict(status="VERIFIED SOFTWARE TEST; no independent-morning acceptance", planned=160,
                   complete=len(results), missing=sum(r["status"] == "MISSING" for r in coverage),
                   complete_matched_groups=complete_groups, n_cut_baselines_reproducing_fault=reproduced,
                   cut_reproduction_gate="PASS" if reproduced >= 3 else "INCOMPLETE / not demonstrated",
                   full_city_matrix_complete=full_city,
                   baseline_validations={f"{r['family']}/{r['day']}": r["validation_passed"] for r in results
                                         if r["scope"] == "city" and r["case"] == "baseline"},
                   elapsed_simulation_s=round(sum(r["elapsed_s"] for r in results), 3))
    state_path = HERE / "evidence/state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    summary["charged_experiment_s"] = round(state.get("elapsed_s", 0), 3)
    summary["clock_check_s"] = round(state.get("clock_check_s", 0), 3)
    summary["retired_cut_runs"] = len(list((HERE / "evidence/retired_equal").glob("cut_*.json")))
    summary["stop_reason"] = state.get("stop_reason", "running")
    write_json(HERE / "evidence/summary.json", summary)
    lines = ["# Results", "", "**VERIFIED SOFTWARE TESTS**, from `evidence/runs/*.json`. These are not",
             "traffic observations in Ulaanbaatar. No simulation here has passed an exam.",
             "All programme timings and study screens are ASSUMED, fixed in PLAN.md.", "",
             f"Completed {len(results)}/160 planned simulations; {summary['missing']} missing. City matrix: " +
             ("complete." if full_city else "**INCOMPLETE**. No city-wide all-programme conclusion is established."),
             f"Complete matched groups: cut-out {complete_groups['cut']}/20; city {complete_groups['city']}/20.",
             f"N cut-out baseline reproductions: {reproduced}; gate: {summary['cut_reproduction_gate']}.", "",
             "Learning days in each family are related. Seeds and demand families remain separate.",
             "No independent-morning confidence range or acceptance verdict is available.", "",
             "## Evidence and safety", "",
             "REPORTED: 51 current-light claims (2022–2025) plus one removed-light claim.",
             "MAPPED candidate coordinates and ASSUMED match confidence are in `evidence/audit.csv`.",
             "The Хайлааст match remains likely; programme and west-side interpretation remain UNKNOWN.",
             f"Available passing isolated checks: {smoke_passes}/7 (17 movements each); current byte proofs: {proof_count}/6.",
             "The byte proof whitelists one junction type,",
             "17 signal references and one added controller; no road/lane/speed/turn geometry is changed.",
             "ASSUMED minimum clearance is 6 s (equal uses 6.5 s nominal), yellow 4 s, cycle 90 s. Clearance is a moving-car",
             "screen, not a guarantee that a blocked junction empties. Programmes are not recommended.", "",
             "The clock check found unequal realised greens in the original nominally equal version.",
             "Its 14 cut-out results are retained in retired_equal, excluded from these comparisons.",
             "The correction uses 12 s equal greens and assigns the spare half-second to clearing.",
             "This technical correction followed initial demand tests; PLAN.md preserves that exception.", "",
             "## Completed matched comparisons", "",
             "Delay intervals below bound mean scheduled-car delay within the 5399 s horizon.",
             "The ratio range uses new lower / baseline upper through new upper / baseline lower.",
             "Eventual upper delay is unbounded when unfinished or lifted cars exist.",
             "Absolute city/crossing-cohort bounds, unfinished and lifted shares, internal long waits",
             "and through demand/service are tabulated in `evidence/measures.csv`. Individual lane",
             "locations and car identifiers remain in each completed run's JSON.", "",
             "| Scope | Family/day | Programme | Here lifts before→after | Here >=300 s before→after | Nearby lifts before→after | Delay ratio bounds | Main service min ratio | Failed screens |",
             "|---|---|---|---:|---:|---:|---|---:|---|"]
    for r in comparisons:
        fmt = lambda v: "unbounded" if v is None else f"{v:.3f}"
        lines.append(f"| {r['scope']} | {r['family']}/{r['day']} | {r['case']} | "
                     f"{r['local_lifts_base']}→{r['local_lifts_new']} | {r['stand300_base']}→{r['stand300_new']} | "
                     f"{r['nearby_lifts_base']}→{r['nearby_lifts_new']} | {fmt(r['delay_ratio_lower'])}–{fmt(r['delay_ratio_upper'])} | "
                     f"{fmt(r['min_main_service_ratio'])} | {r['failed_screens'] or 'none; acceptance unavailable'} |")
    lines += ["", "## What holds across programmes", ""]
    for scope in ("cut", "city"):
        paired = [r for r in comparisons if r["scope"] == scope]
        full_pairs = [r for r in paired if all((scope, r["family"], r["day"], c) in by_key for c in CASES)]
        if not full_pairs:
            lines += [f"{scope}: no complete four-case group; all-programme conclusions are unavailable.", ""]
            continue
        reduced = sum(r["local_lifts_improve"] and r["stand300_improves"] for r in full_pairs)
        rejected = sum(bool(r["failed_screens"]) for r in full_pairs)
        lines += [f"{scope}: {reduced}/{len(full_pairs)} programme/morning pairs meet both local-event screens;",
                  f"{rejected}/{len(full_pairs)} fail at least one full diagnostic screen.",
                  "These counts describe completed groups only; inspect each programme and family above.", ""]
    lines += ["## Limitations and unfinished work", "",
              "The primary matrix does not include the optional yielding-west-right demand sensitivity;",
              "only its safety and isolated movement checks were run. Its physical approach is UNKNOWN.",
              "Cut-out entries use learned visits with recorded boundary times; lane, entry speed and",
              "open boundary queues are ASSUMED. These visits are not the original full-city arrivals",
              "under each new programme, and omitted single-edge fragments contain no local turn.",
              "The existing 300 s teleport option was reproduced unchanged to expose lifts, not as a repair.",
              "A successful reduced-demand software screen would still be experimental and would not",
              "validate this city simulation. No traffic counts or exam data were used.",
              "Missing runs are listed in coverage.csv. The runner enforces the persisted experiment budget",
              "and refuses stale fingerprints. The extra chance1000/chance2000 seed repeats were not run.",
              "A complete independent-morning exam remains unavailable."]
    (HERE / "RESULTS.md").write_text("\n".join(lines) + "\n")
    print("completed", len(results), "/ 160; matched groups", complete_groups,
          "N cut reproductions", reproduced, "city complete", full_city)


if __name__ == "__main__":
    main()
