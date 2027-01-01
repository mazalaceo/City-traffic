"""Verify accounting, original evidence matches and resource limits offline."""

import gzip
import hashlib
import json
from pathlib import Path

from measure_runs import HERE, ROOT, digest, save


def main():
    with gzip.open(HERE / "evidence/runs.json.gz", "rt") as stream:
        packed = json.load(stream)
    runs = packed["runs"]
    keys, validations = set(), []
    for row in runs:
        job = row["fingerprint"]["job"]
        key = job["name"], job["seed"]
        if key in keys:
            raise ValueError("Duplicate completed run")
        keys.add(key)
        assert row["scheduled"] == row["entered"] + row["never_entered"]
        assert sum(row["entries_5min"]) == row["entered"]
        assert row["available_mb"] >= 4000 and row["wall_s"] < 1200
        assert row["command"][row["command"].index("--threads") + 1] == "1"
        assert digest(ROOT / job["net"]) == row["fingerprint"]["net"]
        assert digest(ROOT / job["routes"]) == row["fingerprint"]["routes"]
        for path, fingerprint in job.get("additional_sha256", {}).items():
            assert digest(ROOT / path) == fingerprint, path
        assert digest(HERE / "entry_guard.py") == row["fingerprint"]["guard"]
        assert digest(HERE / "measure_runs.py") == row["fingerprint"]["runner"]
        if "gzip_reader_sha256" in job:
            assert digest(HERE / "measure_reported.py") == job["gzip_reader_sha256"]
        checkpoint = HERE / ".work/checkpoints" / f"{job['name'].replace('/', '_')}_{job['seed']}.json.gz"
        with gzip.open(checkpoint, "rt") as stream:
            full = json.load(stream)
        details = full["by_entrance"]
        assert hashlib.sha256(json.dumps(details, sort_keys=True).encode()).hexdigest() == row["all_entrance_details_sha256"]
        assert sum(edge["scheduled"] for edge in details.values()) == row["scheduled"]
        if job["name"].startswith("lane_counts/"):
            _, demand, case = job["name"].split("/")
            path = ROOT / f"city/micro/network/lane_counts/evidence/local_measured/{demand}_{case}_{job['seed']}.json"
            original = json.loads(path.read_text())
            measured = (row["waiting_to_enter_s"] + row["delay_on_road_s"]) / row["scheduled"]
            same = (original["entered"] == row["entered"] and original["scheduled"] == row["scheduled"]
                    and original["never_entered"] == row["never_entered"]
                    and len(original["collisions"]) == row["collisions"]
                    and abs(original["delay_per_scheduled_s"] - measured) <= .0000051)
            validations.append(dict(run=key, original=str(path.relative_to(ROOT)), matches=same))
            assert same, key
    expected = set()
    for path in (HERE / ".work").glob("*.json"):
        jobs = json.loads(path.read_text())
        if isinstance(jobs, list):
            expected.update((job["name"], job["seed"]) for job in jobs if "name" in job)
    assert expected == keys, (len(expected), len(keys), sorted(expected - keys))
    groups = {}
    for name, seed in keys:
        groups.setdefault(name, set()).add(seed)
    assert len(runs) == 432 and len(groups) == 144, (len(runs), len(groups))
    assert all(len(seeds) == 3 for seeds in groups.values())
    source_files = {}
    for group in packed["source_groups"]:
        for path, fingerprint in group.items():
            if not path.startswith("city/micro/audit/entry_check/"):
                source_files[path] = fingerprint
    for path, fingerprint in source_files.items():
        assert digest(ROOT / path) == fingerprint, path
    with gzip.open(HERE / "evidence/published.json.gz", "rt") as stream:
        published = json.load(stream)
    for path, fingerprint in published["inputs_sha256"].items():
        assert digest(ROOT / "city/micro" / path) == fingerprint, path
    evidence_bytes = sum(path.stat().st_size for path in (HERE / "evidence").iterdir() if path.is_file())
    unique = {}
    for path in HERE.rglob("*"):
        if path.is_file():
            st = path.stat()
            unique[st.st_dev, st.st_ino] = st.st_size
    owned_bytes = sum(unique.values())
    assert evidence_bytes < 500_000 and owned_bytes < 400_000_000
    report = dict(status="VERIFIED SOFTWARE TEST accounting; no traffic acceptance",
                  runs=len(runs), cases=len(groups), source_files_unchanged=len(source_files),
                  published_files_unchanged=len(published["inputs_sha256"]),
                  original_lane_count_matches=validations, evidence_bytes_before_this_record=evidence_bytes,
                  owned_unique_bytes=owned_bytes, minimum_available_mb=min(row["available_mb"] for row in runs),
                  longest_wall_s=max(row["wall_s"] for row in runs))
    save(HERE / "evidence/verification.json.gz", report)
    final_evidence_bytes = sum(path.stat().st_size for path in (HERE / "evidence").iterdir() if path.is_file())
    assert final_evidence_bytes < 500_000
    print("VERIFIED", len(runs), "runs in", len(groups), "cases;", len(validations), "lane-count replays match")
    print("VERIFIED evidence bytes", final_evidence_bytes,
          "owned unique bytes", owned_bytes, "longest seconds", report["longest_wall_s"],
          "minimum available MB", report["minimum_available_mb"])


if __name__ == "__main__":
    main()
