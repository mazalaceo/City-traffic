"""Check saved experiment inputs and matched pairs without starting SUMO."""

import json
from pathlib import Path
import xml.etree.ElementTree as ET

from common import DATA, HERE, NET, PROGRAMS, SUMO_ROOT, checksum, safe_options, settings, write_json
from common import events
from runner import demand, trip_metrics


def main():
    hashes = {}

    def digest(path):
        path = Path(path)
        if path not in hashes:
            hashes[path] = checksum(path)
        return hashes[path]

    results = [json.loads(p.read_text()) for p in sorted((HERE / "evidence/runs").glob("*.json"))]
    by_key = {(r["scope"], r["family"], r["day"], r["case"]): r for r in results}
    failures = []
    additional = {}
    area = json.loads((HERE / "work/area.json").read_text())
    geometry = json.loads((HERE / "evidence/geometry.json").read_text())
    from common import APPROACHES
    area["main"] = sorted({(t["from"], t["to"]) for t in geometry["turns"]
                           if t["from"] in (APPROACHES[0], APPROACHES[2]) and t["dir"] == "s"})
    full_demand = 0
    for _, item in ET.iterparse(DATA / "v25p/trips.xml"):
        if item.tag == "flow":
            raise ValueError("Full demand must list individual cars")
        if item.tag in ("trip", "vehicle"):
            full_demand += 1
            item.clear()
    if full_demand <= 0 or 26352 > .30 * full_demand + 1e-8:
        failures.append("The city sample exceeds 30 percent of full demand")
    for r in results:
        key = f"{r['scope']}/{r['family']}/{r['day']}/{r['case']}"
        source = DATA / "learned" / r["family"] / f"day_{r['day']:03}"
        opts = settings(source / "tripinfo.xml")
        net = DATA / NET if r["case"] == "baseline" else HERE / "work" / (r["case"] + ".net.xml.gz")
        route = source / "routes.rou.xml" if r["scope"] == "city" else HERE / "work/cuts" / f"{r['family']}_{r['day']:03}.rou.xml"
        expected = dict(net=digest(net), routes=digest(route), options=safe_options(opts),
                        source_tripinfo=digest(source / "tripinfo.xml"), source_log=digest(source / "sumo.log"),
                        runner=digest(HERE / "runner.py"), common=digest(HERE / "common.py"), probe=digest(HERE / "probe"),
                        area=digest(HERE / "work/area.json"), geometry=digest(HERE / "evidence/geometry.json"))
        if expected != r["fingerprint"]:
            failures.append(key + ": input/code fingerprint mismatch")
        if "additional-files" in opts:
            additional[f"{r['family']}/{r['day']}"] = digest(source / Path(opts["additional-files"]).name)
        if r["available_mb"] < 4000 or r["elapsed_s"] >= 1200:
            failures.append(key + ": memory/time limit")
        if r["scope"] == "city" and r["scheduled"] != 26352:
            failures.append(key + ": wrong city sample")
        if r["scope"] == "city" and r["case"] == "baseline" and not r.get("validation_passed"):
            failures.append(key + ": failed baseline reproduction")
        if r["seed"] != opts["seed"]:
            failures.append(key + ": source seed mismatch")
        if r["scope"] == "city" and r["case"] == "baseline":
            cars, cohort, main = demand(route, area)
            source_events = events(source / "sumo.log")
            metrics, trip_hash = trip_metrics(source / "tripinfo.xml", cars, cohort, source_events, float(opts["end"]))
            event_hash = __import__("hashlib").sha256(json.dumps(source_events, sort_keys=True).encode()).hexdigest()
            if (metrics != r["metrics"] or trip_hash != r["trip_outcome_sha256"]
                    or event_hash != r["lift_event_sha256"] or not r.get("source_metrics_equal")
                    or len(cars) != r["scheduled"] or len(cohort) != r["crossing_cohort"] or main != r["main_demand"]):
                failures.append(key + ": recomputed source baseline mismatch")
        for group in ("city", "crossing"):
            m = r["metrics"][group]
            if m.get("cars", 0) and not 0 <= m["delay_lower_s"] <= m["delay_upper_s"]:
                failures.append(key + ": invalid delay bounds")
        base = by_key.get((r["scope"], r["family"], r["day"], "baseline"))
        if base:
            for field in ("scheduled", "seed", "crossing_cohort", "main_demand"):
                if r[field] != base[field]:
                    failures.append(key + ": unmatched " + field)
            if r["fingerprint"]["routes"] != base["fingerprint"]["routes"]:
                failures.append(key + ": unmatched route bytes")
    for case in ("baseline",) + PROGRAMS + tuple(p + "_west_right" for p in PROGRAMS):
        smoke = json.loads((HERE / "evidence" / ("smoke_" + case + ".json")).read_text())
        if (not smoke["passed"] or smoke["finished"] != 17 or smoke["lifts"] or smoke["collisions"]
                or smoke["returncode"] != 0 or smoke["available_mb"] < 4000 or smoke["elapsed_s"] >= 1200):
            failures.append(case + ": isolated movement gate")
        net = DATA / NET if case == "baseline" else HERE / "work" / (case + ".net.xml.gz")
        if smoke["net_sha256"] != digest(net):
            failures.append(case + ": isolated-check network changed")
        if case != "baseline":
            proof = json.loads((HERE / "evidence" / (case + "_proof.json")).read_text())
            if not proof["byte_proof_passed"] or proof["source_sha256"] != digest(DATA / NET) or proof["patched_sha256"] != digest(net):
                failures.append(case + ": byte-proof input changed")
    clocks = json.loads((HERE / "evidence/clock_checks.json").read_text())
    for case in PROGRAMS:
        clock = next((r for r in clocks if r["case"] == case), None)
        if not clock or not clock["exact_90s_cycle"] or clock["net_sha256"] != digest(HERE / "work" / (case + ".net.xml.gz")):
            failures.append(case + ": signal clock gate")
        elif case == "equal" and not clock.get("equal_realised_greens"):
            failures.append(case + ": unequal realised greens")
        if clock:
            durations = clock["phase_durations_s"]
            count = 6 if case == "permissive" else 12
            if (clock["available_mb"] < 4000 or clock["elapsed_s"] >= 1200
                    or len(clock["stable_cycle_s"]) < 2 or any(v != 90 for v in clock["stable_cycle_s"])
                    or set(durations) != {str(i) for i in range(count)}
                    or any(ds != [4] for p, ds in durations.items() if int(p) % 3 == 1)
                    or any(min(ds) < 6 for p, ds in durations.items() if int(p) % 3 == 2)
                    or (case == "equal" and any(ds != [12] for p, ds in durations.items() if int(p) % 3 == 0))):
                failures.append(case + ": actual clock durations or resource limit")
    archive = HERE / "evidence/retired_equal"
    manifest = json.loads((archive / "manifest.json").read_text())
    for name, expected_hash in manifest["files"].items():
        if digest(archive / name) != expected_hash:
            failures.append("Retired evidence changed: " + name)
    for name, expected_hash in manifest["maps"].items():
        if digest(HERE / "work" / name) != expected_hash:
            failures.append("Retired map changed: " + name)
    state = json.loads((HERE / "evidence/state.json").read_text())
    if state["elapsed_s"] > 10800:
        failures.append("experiment budget exceeded")
    if state.get("in_progress") or state.get("review_in_progress") or state.get("safety_in_progress"):
        failures.append("unfinished run marker remains")
    evidence_bytes = sum(p.stat().st_size for p in (HERE / "evidence").rglob("*") if p.is_file())
    own_bytes = sum(p.stat().st_size for p in HERE.rglob("*") if p.is_file())
    if evidence_bytes > 2_000_000 or own_bytes > 400_000_000:
        failures.append("storage allowance exceeded")
    library_hash = digest(SUMO_ROOT / "lib64/libsumocpp.so")
    verification_path = HERE / "evidence/verification.json"
    if verification_path.exists():
        previous = json.loads(verification_path.read_text())
        if previous["installed_library_sha256"] != library_hash:
            failures.append("Installed simulation library changed since the previous check")
        for name, old_hash in previous["additional_source_hashes"].items():
            if additional.get(name) != old_hash:
                failures.append("Additional source input changed: " + name)
    result = dict(status="VERIFIED saved SOFTWARE TEST inputs; not city validation", passed=not failures,
                  completed_results=len(results), failures=failures, evidence_bytes_before_verification=evidence_bytes,
                  own_bytes=own_bytes, additional_source_hashes=additional,
                  full_demand_cars=full_demand, city_sample_cars=26352,
                  installed_library_sha256=library_hash,
                  probe_source_sha256=digest(HERE / "probe.cpp"))
    output = HERE / "evidence/verification_failed.json" if failures else verification_path
    write_json(output, result)
    print("PASS" if not failures else "FAIL", len(results), "saved runs; failures", len(failures),
          "evidence bytes", evidence_bytes, "own bytes", own_bytes)
    if failures:
        raise ValueError("Saved experiment verification failed: " + "; ".join(failures[:5]))


if __name__ == "__main__":
    main()
