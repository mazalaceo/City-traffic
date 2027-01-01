"""Run the fixed queue, one morning at a time, with durable checkpoints."""
import argparse
import contextlib
import errno
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import re
import signal
import subprocess
import sys
import time
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from city.micro.learn.sequences.common import (MEASURED, MICRO, SEEDS, SIDES, THREADS,
    ResourceShortage, atomic, checked, compress, digest, freeze, read, resources, resolve, size, sync_dir, writer)
from city.micro.learn.sequences.make import check_pair, defaults, prepare

class SimulationCrash(RuntimeError):
    pass


class KilledWorker(ResourceShortage):
    pass


BASE_COMMAND = None
LOCK_FD = None
OWNER_FD = int(os.environ["METHOD_QUEUE_FD"]) if "METHOD_QUEUE_FD" in os.environ else None
ACTIVE_ROOT = None


def build_command(*args):
    """The sole command hook. A later standing-car recorder can wrap this."""
    if BASE_COMMAND is None:
        raise RuntimeError("command hook is not attached to the learner")
    command = BASE_COMMAND(*args)
    for flag in ("--tripinfo-output", "--vehroute-output"):
        command[command.index(flag) + 1] += ".gz"
    command += ["--step-length", "1", "--threads", "1", "--precision", "17"]
    day = int(Path(args[2]).name.split("_")[-1])
    if day in MEASURED and (MICRO / "learn/stands/counter.py").exists():
        fifo = Path(args[2]) / "fcd.pipe"
        fifo.unlink(missing_ok=True)
        os.mkfifo(fifo)
        command += ["--fcd-output", str(fifo), "--fcd-output.attributes", "id,speed,lane"]
    atomic(Path(args[2]) / "command.json", command)
    return command


@contextlib.contextmanager
def deadline(seconds=10800):
    def expired(signum, frame):
        raise ResourceShortage("morning reached its 3 hour wall-clock limit")
    old = signal.signal(signal.SIGALRM, expired)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def check_exit(code, reader_code=None, console=''):
    """Signal 9 takes precedence even if a broken pipe also stops SUMO."""
    if code == -9 or reader_code == -9:
        raise KilledWorker('simulation or observer killed by signal 9')
    if code:
        if 'No space left' in console or 'bad_alloc' in console:
            raise ResourceShortage('SUMO stopped for disk or memory')
        raise SimulationCrash(f'SUMO failed with exit code {code}; see console.txt')
    if reader_code not in (None,0):
        raise SimulationCrash('standing reader failed its output checks')


def checked_log(folder, expected_end):
    try:
        log_text = (Path(folder) / 'sumo.log').read_text()
    except FileNotFoundError as error:
        raise SimulationCrash('SUMO log is missing') from error
    ended = re.search(r'Simulation ended at time: ([0-9.]+)', log_text)
    if ended is None or float(ended.group(1).rstrip('.')) != expected_end:
        raise SimulationCrash('SUMO log did not cover the requested window')
    if 'Error:' in log_text:
        raise SimulationCrash('fatal error in SUMO log')


def measured_sumo(command, folder):
    """Stop only this child on error, timeout or the storage ceiling."""
    folder = Path(folder)
    before = wait_resources(ACTIVE_ROOT or folder, folder)
    start = time.monotonic()
    peak = 0
    peak_bytes = 0
    env = {**os.environ, **THREADS, "SUMO_HOME": str(Path(command[0]).parent.parent)}
    reader = None
    if "--fcd-output" in command:
        reader = subprocess.Popen([sys.executable, str(Path(__file__).with_name("recorder.py")),
            str(folder), command[command.index("--begin")+1], command[command.index("--end")+1]], env=env, pass_fds=tuple(f for f in (LOCK_FD, OWNER_FD) if f is not None))
    with open(folder / "console.txt", "w") as console:
        with subprocess.Popen(command, stdout=console, stderr=console, env=env,
                              pass_fds=tuple(f for f in (LOCK_FD, OWNER_FD) if f is not None)) as child:
            atomic(folder / "process.json", {"pid": child.pid, "started": time.time(),
                "start_ticks": Path(f"/proc/{child.pid}/stat").read_text().rsplit(")",1)[1].split()[19]})
            try:
                while child.poll() is None:
                    status = Path(f"/proc/{child.pid}/status")
                    if status.exists():
                        for line in status.read_text().splitlines():
                            if line.startswith("VmRSS:"):
                                peak = max(peak, int(line.split()[1]))
                    if reader is not None and reader.poll() not in (None, 0):
                        check_exit(child.poll() or 0, reader.returncode)
                    if time.monotonic() - start > 10790:
                        raise ResourceShortage("SUMO reached its 3 hour wall-clock limit")
                    if ACTIVE_ROOT:
                        peak_bytes = max(peak_bytes, size(ACTIVE_ROOT))
                    if peak_bytes >= 1_200_000_000:
                        raise ResourceShortage("own output reached the 1.2 GB stop threshold")
                    time.sleep(0.2)
                check_exit(child.returncode, reader.poll() if reader is not None else None,
                           (folder / "console.txt").read_text(errors="replace"))
            except BaseException:
                if reader is not None and reader.poll() is None:
                    reader.terminate()
                    reader.wait()
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()
                raise
    if reader is not None:
        check_exit(0, reader.wait(timeout=60))
        from city.micro.learn.sequences.recorder import finish as finish_stands
        try:
            finish_stands(folder)
        except OSError as error:
            if error.errno in (errno.ENOMEM, errno.ENOSPC, errno.EDQUOT):
                raise ResourceShortage('standing output stopped for memory or disk') from error
            raise SimulationCrash('standing events failed output checks') from error
        except (ValueError, KeyError, ET.ParseError) as error:
            raise SimulationCrash("standing events failed output checks") from error
    expected_end = float(command[command.index("--end")+1])
    checked_log(folder, expected_end)
    elapsed = time.monotonic() - start
    atomic(folder / "performance.json", {"status": "VERIFIED", "source": "process clock and /proc RSS",
        **before, "sumo_seconds": elapsed, "sumo_peak_rss_mb": peak / 1024,
        "output_peak_bytes_during_sumo": peak_bytes,
        "learner_peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024})
    return elapsed


@contextlib.contextmanager
def attach():
    global BASE_COMMAND
    sys.path.insert(0, str(MICRO / "learn"))
    import simulate
    from learning import Learner, load_config
    names = ("sumo_command", "run_sumo", "read_tripinfo", "read_vehroutes")
    previous = {name: getattr(simulate, name) for name in names}
    old_base = BASE_COMMAND
    BASE_COMMAND = previous["sumo_command"]

    def read_info(path):
        try:
            with gzip.open(str(path) + ".gz", "rb") as stream:
                return previous["read_tripinfo"](stream)
        except (OSError, ValueError, ET.ParseError) as error:
            raise SimulationCrash("tripinfo failed output checks") from error

    def read_routes(path, index):
        try:
            with gzip.open(str(path) + ".gz", "rb") as stream:
                return previous["read_vehroutes"](stream, index)
        except (OSError, ValueError, KeyError, ET.ParseError) as error:
            raise SimulationCrash("driven routes failed output checks") from error

    simulate.sumo_command = build_command
    simulate.run_sumo = measured_sumo
    simulate.read_tripinfo = read_info
    simulate.read_vehroutes = read_routes
    try:
        yield Learner, load_config
    finally:
        for name, value in previous.items():
            setattr(simulate, name, value)
        BASE_COMMAND = old_base


def memory_digest(path):
    """Compare saved memory bytes, leaving out only computing-time counters."""
    import numpy as np
    result = hashlib.sha256()
    with np.load(path) as state:
        for key in sorted(state.files):
            array = state[key]
            result.update(key.encode())
            if key == "meta":
                meta = json.loads(str(array))
                for row in meta["summaries"]:
                    for timer in ("sumo_s", "total_s"):
                        row.pop(timer)
                result.update(json.dumps(meta, sort_keys=True).encode())
            else:
                result.update(str((array.dtype.str, array.shape)).encode())
                result.update(array.tobytes())
    return result.hexdigest()


def archive(run, seed, side, day, root):
    """A receipt is committed before removing any of its raw source files."""
    folder = run / f"day_{day:03d}"
    receipt = folder / "receipt.json"
    if receipt.exists():
        from city.micro.compare.method1 import checked_receipt
        checked_receipt(folder, root)
    else:
        files = {}
        summary = next(json.loads(line) for line in (run / "days.jsonl").read_text().splitlines()
                       if json.loads(line)["day"] == day)
        result_hash = hashlib.sha256()
        for name, tag in (("tripinfo.xml.gz", "tripinfo"), ("vehroute.xml.gz", "vehicle")):
            entries = []
            with gzip.open(folder / name, "rb") as stream:
                for _, item in ET.iterparse(stream):
                    if item.tag == tag:
                        entries.append((item.get("id"), ET.tostring(item, encoding="unicode").strip()))
                        item.clear()
            for _, text in sorted(entries):
                result_hash.update(text.encode())
        atomic(folder / "outcome.json", {"status": "VERIFIED", "source": "SUMO car records, excluding headers",
            "cars_sha256": result_hash.hexdigest(),
            "memory_sha256": memory_digest(run / "state.npz"),
            "summary": {k: v for k, v in summary.items() if k not in ("sumo_s", "total_s")}})
        for name, suffix in (("routes.rou.xml", ".xz"), ("sumo.log", ".gz")):
            compress(folder / name, folder / (name + suffix))
            files[name + suffix] = digest(folder / (name + suffix))
        # SUMO uses faster, larger gzip output. Repack the same XML for storage.
        compress(folder / "tripinfo.xml.gz", folder / "tripinfo.xml.gz")
        files["tripinfo.xml.gz"] = digest(folder / "tripinfo.xml.gz")
        if (folder / "stands.jsonl.gz").exists():
            with open(folder / "stands.jsonl.gz", "rb") as stream:
                os.fsync(stream.fileno())
            files["stands.jsonl.gz"] = digest(folder / "stands.jsonl.gz")
        files["command.json"] = digest(folder / "command.json")
        files["outcome.json"] = digest(folder / "outcome.json")
        if (folder / "standing.json").exists():
            files["standing.json"] = digest(folder / "standing.json")
        atomic(receipt, {"status": "VERIFIED", "source": "completed learner morning",
            "seed": seed, "side": side, "day": day, "created_ns": time.time_ns(),
            "lock_sha256": digest(root / "lock.json"), "files": files,
            "command": read(folder / "command.json")})
    # A stop during deletion is harmless: gzip files and receipt are already safe.
    for name in ("tripinfo.xml", "routes.rou.xml", "vehroute.xml", "sumo.log",
                 "vehroute.xml.gz", "edges.xml", "measure.add.xml", "console.txt"):
        (folder / name).unlink(missing_ok=True)
    for path in folder.glob("*.tmp"):
        path.unlink()
    sync_dir(folder)


def discard_day(run, day):
    folder = run / f"day_{day:03d}"
    if not folder.exists():
        return
    # Only exact learner output names are removed, under our owned run folder.
    for name in ("tripinfo.xml", "tripinfo.xml.gz", "routes.rou.xml", "vehroute.xml", "vehroute.xml.gz", "sumo.log", "edges.xml",
                 "measure.add.xml", "console.txt", "command.json", "performance.json", "process.json", "fcd.pipe", "spans.tsv", "standing.json", "stands.jsonl.gz"):
        (folder / name).unlink(missing_ok=True)
    if any(folder.iterdir()):
        raise ValueError("unexpected file in an unmeasured morning; refusing to delete it")
    folder.rmdir()


def restore_archives(run, learner, seed, side, root, measured):
    for day in range(1, learner.day + 1):
        if day in measured:
            archive(run, seed, side, day, root)
        else:
            discard_day(run, day)


def finish(run, seed, side, root, days, measured):
    for name in ("days.jsonl", "details.jsonl"):
        with open(run / name, "rb") as stream:
            os.fsync(stream.fileno())
    files = {name: digest(run / name) for name in ("days.jsonl", "details.jsonl", "config.json", "owner.json")}
    for day in measured:
        folder = run / f"day_{day:03d}"
        for path in folder.iterdir():
            if path.is_file():
                files[str(path.relative_to(run))] = digest(path)
    retained = sum((run / name).stat().st_size for name in files)
    if retained >= 19_900_000:
        raise ResourceShortage(f"retained sequence would exceed 20 MB: {retained} bytes")
    atomic(run / "complete.json", {"status": "VERIFIED", "source": "completed learning sequence",
        "seed": seed, "side": side, "days": days, "measured": measured,
        "lock_sha256": digest(root / "lock.json"), "files": files, "retained_bytes": retained})
    cleanup_complete(run)


def cleanup_complete(run):
    for name in ("state.npz", "state.tmp.npz"):
        (run / name).unlink(missing_ok=True)


def fail_sequence(run, day, problem):
    """Keep the error and finished mornings; release this failed day's raw files."""
    console = run / f"day_{day:03d}/console.txt"
    if console.exists():
        with open(console, "rb") as stream:
            stream.seek(max(0, console.stat().st_size - 4000))
            problem["console_tail"] = stream.read().decode("utf-8", errors="replace")
    for name in ("days.jsonl", "details.jsonl"):
        if (run / name).exists():
            with open(run / name, "rb") as stream:
                os.fsync(stream.fileno())
    atomic(run / "failed.json", problem)
    discard_day(run, day)
    cleanup_complete(run)


def sequence(root, seed, side, lock, days=12, measured=MEASURED, stop_after=None):
    """Restart from committed memory, even after a stop during evening or archiving."""
    with attach() as (Learner, load_config):
        return drive_sequence(root, seed, side, lock, days, measured, stop_after, Learner, load_config)


def drive_sequence(root, seed, side, lock, days, measured, stop_after, Learner, load_config):
    root = Path(root)
    run = root / f"seed_{seed}" / side
    owner = {"seed": seed, "side": side, "lock_sha256": digest(root / "lock.json")}
    if run.exists() and not (run / "owner.json").exists() and any(run.iterdir()):
        raise ValueError("run folder is not owned by this queue")
    run.mkdir(parents=True, exist_ok=True)
    sync_dir(run.parent)
    if (run / "owner.json").exists() and read(run / "owner.json") != owner:
        raise ValueError("run folder belongs to another sequence")
    atomic(run / "owner.json", owner)
    if (run / "complete.json").exists():
        cleanup_complete(run)
        return
    if (run / "failed.json").exists():
        discard_day(run, read(run / "failed.json")["day"])
        cleanup_complete(run)
        return
    from city.micro.learn.sequences.common import resolve
    cfg = load_config({"net": str(resolve(lock["inputs"][f"net_{side}"])),
        "trips": str((run.parent / f"{side}.trips.xml.gz").resolve()), "seed": seed,
        "days": days, "end_s": lock["policy"]["end"], "keep_raw_days": 12})
    config_file = run / "config.json"
    stored_cfg = {**cfg, "net": lock["inputs"][f"net_{side}"], "trips": f"../{side}.trips.xml.gz"}
    if config_file.exists() and read(config_file) != stored_cfg:
        raise ValueError("learning settings changed after start")
    atomic(config_file, stored_cfg)
    with deadline():
        learner = Learner(cfg, run)
    restore_archives(run, learner, seed, side, root, measured)
    attempts_path = run / "attempts.json"
    attempts = read(attempts_path) if attempts_path.exists() else {}
    while learner.day < days:
        day = learner.day + 1
        key = str(day)
        attempts.setdefault(key, {"failures": [], "starts": 0})
        # A stop may fall between saving failure two and marking the sequence.
        if len(attempts[key]["failures"]) >= 2:
            fail_sequence(run, day, {"status": "VERIFIED", "source": "queue failures",
                "day": day, "sim_seed": seed * 1000 + day, "attempts": 2,
                "failures": attempts[key]["failures"], "lock_sha256": owner["lock_sha256"]})
            return
        # A hard stop repeats the same seed, but does not invent a diagnosed failure.
        attempts[key]["starts"] += 1
        atomic(attempts_path, attempts)
        started = time.monotonic()
        try:
            wait_resources(root, run)
            (run / "blocked.json").unlink(missing_ok=True)
            with deadline():
                summary = learner.run_day()
        except KilledWorker as error:
            note_kill(run, day, str(error))
            raise
        except ResourceShortage as error:
            atomic(run / "blocked.json", {"status": "VERIFIED", "source": "resource guard",
                "day": day, "reason": str(error)})
            raise
        except (ValueError, RuntimeError) as error:
            if not isinstance(error, SimulationCrash) and "accounting error" not in str(error):
                atomic(run / "blocked.json", {"reason": "learner stopped; review error", "error": str(error)})
                raise ResourceShortage("learner stopped; restart after review") from error
            attempts[key]["failures"].append({"error": str(error), "seconds": time.monotonic() - started})
            atomic(attempts_path, attempts)
            if len(attempts[key]["failures"]) >= 2:
                fail_sequence(run, day, {"status": "VERIFIED", "source": "queue failures",
                    "day": day, "sim_seed": seed * 1000 + day, "attempts": 2,
                    "failures": attempts[key]["failures"], "lock_sha256": owner["lock_sha256"]})
                print(f"seed {seed} {side}: morning {day} failed twice", flush=True)
                return
            with deadline():
                learner = Learner(cfg, run)
            restore_archives(run, learner, seed, side, root, measured)
            continue
        # Learner.save has replaced state.npz. Flush it before discarding raw data.
        with open(run / "state.npz", "rb") as stream:
            os.fsync(stream.fileno())
        sync_dir(run)
        restore_archives(run, learner, seed, side, root, measured)
        print(f"seed {seed} {side}: morning {summary['day']}/{days} saved ({summary['total_s']} s)", flush=True)
        if stop_after is not None and learner.day >= stop_after:
            return
    finish(run, seed, side, root, days, measured)


def wait_resources(root, folder, reserve_mb=0):
    # Admission waiting is not part of the morning's computing-time budget.
    remaining = signal.alarm(0)
    logged = False
    try:
        while True:
            try:
                result = resources(root)
                if result['available_memory_mb'] < 3500 + reserve_mb:
                    raise ResourceShortage('waiting for learner memory headroom')
                (Path(folder) / "waiting.json").unlink(missing_ok=True)
                return result
            except ResourceShortage:
                if not logged:
                    atomic(Path(folder) / "waiting.json", {"status": "VERIFIED", "reason": "waiting for memory or disk"})
                    print("waiting for memory or disk; checking every 30 seconds", flush=True)
                    logged = True
                time.sleep(30)
    finally:
        if remaining:
            signal.alarm(remaining)


def note_kill(run, day, reason):
    path = Path(run) / "housekeeping.json"
    rows = read(path) if path.exists() else []
    rows.append({"day": day, "reason": reason, "time": time.time()})
    atomic(path, rows)
    return sum(r["day"] == day for r in rows)


def worker(root, seed, side, proof=False):
    global ACTIVE_ROOT, LOCK_FD
    ACTIVE_ROOT = Path(root)
    def stopped(signum, frame):
        raise ResourceShortage("worker stopped by signal")
    signal.signal(signal.SIGTERM, stopped)
    run = ACTIVE_ROOT / f"seed_{seed}" / side
    run.mkdir(parents=True, exist_ok=True)
    # The scheduler owns this lock. A separate lock file is outside the learner folder.
    with writer(ACTIVE_ROOT / ".arms" / f"{seed}_{side}") as fd:
        LOCK_FD = fd
        lock = checked(root, allow_proof=proof)
        while True:
            if (run / "housekeeping.json").exists():
                rows = read(run / "housekeeping.json")
                if len(rows) >= 5:
                    atomic(run / "blocked.json", {"reason": "signal-9 retry limit (5); restart requires review"})
                    return
            try:
                sequence(root, seed, side, lock, days=1 if proof else 12,
                         measured=[1] if proof else MEASURED)
                return
            except KilledWorker:
                continue
            except ResourceShortage as error:
                atomic(run / "blocked.json", {"reason": str(error)})
                return


def queue(root, proof=False, jobs=3, data=None, reference=None, net_new=None, maps_tried=1):
    from city.micro.learn.sequences.reference import configure, import_reference
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    os.environ.update(THREADS)
    os.environ["NUMBA_CACHE_DIR"] = str(root / "cache")
    with writer(root) as fd:
        lock = (checked(root, allow_proof=proof) if (root / "lock.json").exists()
                else configure(root, defaults(data), proof, reference, net_new, maps_tried))
        if data:
            proposed = defaults(data)
            for key in ("net_F", "full_F", "full_D", "translation"):
                if proposed[key].resolve() != resolve(lock["inputs"][key]):
                    raise ValueError("data directory differs from locked inputs")
        atomic(root / "runtime.json", {"jobs": jobs, "started": time.time()})
        if maps_tried != lock.get("maps_tried", 1):
            raise ValueError("maps-tried differs from the lock")
        if reference and str(Path(reference).resolve()) != lock.get("reference"):
            raise ValueError("reference differs from the lock")
        if net_new and Path(net_new).resolve() != resolve(lock["inputs"]["net_D"]):
            raise ValueError("new map differs from the lock")
        if (lock["mode"] == "proof") != proof:
            raise ValueError("proof and comparison queues cannot be mixed")
        if (root / "result.json").exists():
            raise ValueError("comparison already judged")
        smoke = MICRO / "compare/review_smoke.json"
        if (MICRO / "compare/chief_smoke.json").exists():
            smoke = MICRO / "compare/chief_smoke.json"
        expected = 240_000_000
        if smoke.exists():
            expected = sum(r["retained_bytes"] for r in read(smoke)["maps"].values()) * 20 * 3
        print(f"Expected retained bytes from smoke measurements: {expected}; folder ceiling 1200000000", flush=True)
        tasks = []
        for seed in [101] if proof else SEEDS:
            prepare(root, seed, lock)
            check_pair(root / f"seed_{seed}", lock)
            if lock.get("reference"):
                import_reference(root, seed, lock)
            for side in SIDES:
                run = root / f"seed_{seed}" / side
                if not (run / "complete.json").exists() and not (run / "failed.json").exists():
                    tasks.append((seed, side))
        dispatch(root, tasks, jobs, proof, fd)


def dispatch(root, tasks, jobs, proof, fd):
    active = {}
    orphaned = {}
    stopped = []
    try:
        while tasks or active or orphaned:
            for arm, retry in list(orphaned.items()):
                try:
                    with writer(root / ".arms" / f"{arm[0]}_{arm[1]}"):
                        pass
                except ValueError:
                    # The orphan still occupies a simulation slot.
                    for path in (root / f"seed_{arm[0]}" / arm[1]).glob("day_*/process.json"):
                        info = read(path)
                        stat = Path(f"/proc/{info['pid']}/stat")
                        if time.time()-info['started'] > 10800 and stat.exists():
                            if stat.read_text().rsplit(")",1)[1].split()[19] == info['start_ticks']:
                                os.kill(info['pid'], signal.SIGTERM)
                                orphaned[arm] = False
                                atomic(path.parent.parent / "blocked.json", {"reason": "orphan reached 3 hour limit"})
                    continue
                del orphaned[arm]
                if retry:
                    tasks.insert(0, arm)
                else:
                    stopped.append(arm)
            for proc, arm in list(active.items()):
                status = proc.poll()
                if status is None:
                    continue
                del active[proc]
                seed, side = arm
                run = root / f"seed_{seed}" / side
                if status == -9:
                    orphaned[arm] = note_kill(run, -1, "worker killed by signal 9") < 5
                elif status or not ((run / "complete.json").exists() or (run / "failed.json").exists()):
                    stopped.append(arm)
            if size(root) >= 1_200_000_000:
                atomic(root / "blocked.json", {"reason": "folder reached 1.2 GB"})
                raise ResourceShortage("folder reached 1.2 GB; measured evidence kept")
            if tasks and len(active) + len(orphaned) < jobs:
                wait_resources(root, root, reserve_mb=768)
                free_arm = None
                for arm in tasks:
                    try:
                        with writer(root / ".arms" / f"{arm[0]}_{arm[1]}"):
                            free_arm = arm
                            break
                    except ValueError:
                        pass
                if free_arm is None:
                    time.sleep(1)
                    continue
                tasks.remove(free_arm)
                seed, side = free_arm
                args = [sys.executable, str(Path(__file__)), str(root), "--worker", str(seed), side]
                if proof:
                    args.append("--proof")
                run = root / f"seed_{seed}" / side
                run.mkdir(parents=True, exist_ok=True)
                owner = {"seed": seed, "side": side, "lock_sha256": digest(root / "lock.json")}
                if not (run / "owner.json").exists():
                    if any(run.iterdir()):
                        raise ValueError("unowned arm folder")
                    atomic(run / "owner.json", owner)
                elif read(run / "owner.json") != owner:
                    raise ValueError("arm belongs to another lock")
                proc = subprocess.Popen(args, pass_fds=(fd,), env={**os.environ, "METHOD_QUEUE_FD": str(fd)})
                active[proc] = (seed, side)
                atomic(root / "workers.json", {str(p.pid): list(arm) for p, arm in active.items()})
                time.sleep(1)
            elif active or orphaned:
                time.sleep(0.2)
        if stopped:
            raise ResourceShortage(f"arms stopped for housekeeping; restart retries them: {stopped}")
    finally:
        for proc in active:
            if proc.poll() is None:
                proc.terminate()
            proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3), default=3)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--net-new", type=Path)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--maps-tried", type=int, default=1)
    parser.add_argument("--proof", action="store_true")
    parser.add_argument("--worker", nargs=2, metavar=("SEED", "SIDE"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.worker:
            worker(args.folder, int(args.worker[0]), args.worker[1], args.proof)
        else:
            queue(args.folder, args.proof, args.jobs, args.data, args.reference, args.net_new, args.maps_tried)
    except (ValueError, OSError) as error:
        parser.exit(2, f"STOPPED: {error}\n")


if __name__ == "__main__":
    main()
