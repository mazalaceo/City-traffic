"""Measure actual cycles at the source one-second step, without demand."""

import json
import argparse
import os
from pathlib import Path
import subprocess
import time

from common import HERE, PROGRAMS, SUMO_ROOT, TARGET, checksum, write_json
from runner import memory_check
from safety_budget import charge_check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--timeout", type=float, default=1190)
    args = parser.parse_args()
    if not 0 < args.timeout <= 1190:
        raise ValueError("Timeout must be between zero and 1190 seconds")
    deps = SUMO_ROOT.parent / "sumo_data/.libs"
    binary = HERE / "work/clock_probe"
    command = ["g++", "-std=c++17", "-O1", "-I" + str(SUMO_ROOT / "include"), str(HERE / "clock_probe.cpp"),
               "-L" + str(SUMO_ROOT / "lib64"), "-lsumocpp", "-Wl,-rpath," + str(SUMO_ROOT / "lib64"),
               "-Wl,-rpath," + str(deps), "-Wl,--disable-new-dtags", "-o", str(binary)]
    subprocess.run(command, check=True, timeout=60)
    evidence = HERE / "evidence/clock_checks.json"
    results = json.loads(evidence.read_text()) if evidence.exists() else []
    state_path = HERE / "evidence/state.json"
    for case in PROGRAMS:
        net = HERE / "work" / (case + ".net.xml.gz")
        previous = next((r for r in results if r["case"] == case), None)
        if previous and previous["net_sha256"] == checksum(net) and not args.force:
            print(case, "saved clock check", previous["stable_cycle_s"], flush=True)
            continue
        memory = memory_check()
        out = HERE / "work/clock_changes.json"
        begun = time.monotonic()
        with charge_check("clock_" + case, args.timeout):
            with (HERE / "work/clock_console.txt").open("w") as console:
                subprocess.run([str(binary), str(out), os.path.relpath(net), TARGET], stdout=console,
                               stderr=subprocess.STDOUT, check=True, timeout=args.timeout)
        seconds = time.monotonic() - begun
        changes = json.loads(out.read_text())
        starts = [t for t, p in changes if p == 0]
        # Ignore the initial observation: phase events are sampled after stepping.
        periods = [b - a for a, b in zip(starts[1:], starts[2:])]
        durations = {}
        for (t, p), (u, _) in zip(changes[1:], changes[2:]):
            durations.setdefault(str(p), set()).add(u - t)
        result = dict(status="VERIFIED SOFTWARE TEST without demand", case=case,
                      source_step_s=1, available_mb=memory, elapsed_s=round(seconds, 3),
                      net_sha256=checksum(net), stable_cycle_s=periods,
                      phase_durations_s={p: sorted(d) for p, d in durations.items()},
                      exact_90s_cycle=bool(periods) and all(p == 90 for p in periods), changes=changes)
        greens = {d for p, ds in result["phase_durations_s"].items() if int(p) % 3 == 0 for d in ds}
        result["equal_realised_greens"] = len(greens) == 1 if case == "equal" else None
        results = [r for r in results if r["case"] != case] + [result]
        write_json(evidence, results)
        state = json.loads(state_path.read_text())
        state["clock_check_s"] = state.get("clock_check_s", 0) + seconds
        write_json(state_path, state)
        print(case, "stable cycles", periods, "phase durations", result["phase_durations_s"], flush=True)
        if not result["exact_90s_cycle"] or (case == "equal" and not result["equal_realised_greens"]):
            raise ValueError("Signal clock gate failed")


if __name__ == "__main__":
    main()
