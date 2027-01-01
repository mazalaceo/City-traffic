"""File identities, fixed rules and one writer. ASSUMED software-test rules."""
import contextlib
import fcntl
import gzip
import hashlib
import json
import lzma
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import time

REPO = Path(__file__).resolve().parents[4]
MICRO = REPO / "city/micro"
METHOD = MICRO / "compare/METHOD_1.md"
SEEDS = list(range(101, 121))
SIDES = ("F", "D")
MEASURED = [10, 11, 12]
POLICY = {"seeds": SEEDS, "days": 12, "measured": MEASURED, "begin": 0,
          "end": 5399, "step": 1, "teleport": 300, "share": 0.3,
          "limit": 1.25, "alpha": 0.0125, "draws": 4000,
          "bootstrap_seed": 1, "sign_seed": 2}
THREADS = {k: "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
                            "MKL_NUM_THREADS", "NUMBA_NUM_THREADS")}


class ResourceShortage(ValueError):
    """Pause the queue; no simulator failure has been observed."""


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def relative(path):
    return os.path.relpath(Path(path).resolve(), REPO)


def resolve(path):
    return (REPO / path).resolve()


def read(path):
    return json.loads(Path(path).read_text())


def atomic(path, value):
    """Replace a complete file, then flush the containing directory."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)
    sync_dir(path.parent)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextlib.contextmanager
def writer(root=None):
    """One result-folder lock covers preparation, queue and judgement."""
    path = (Path(root) / ".queue.lock") if root is not None else Path(tempfile.gettempdir()) / f"method1-{os.getuid()}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError("another sequence tool is running") from error
        yield stream.fileno()


def binary():
    import sumo
    return Path(sumo.SUMO_HOME) / "bin/sumo"


def code_files():
    paths = set((MICRO / "learn").glob("*.py"))
    paths.update((MICRO / "learn/sequences").glob("*.py"))
    paths.update((MICRO / "compare").glob("*.py"))
    paths.update((MICRO / "learn/stands").glob("*.py"))
    # control.py imports these helpers while translating the trip ends.
    for folder in ("network/working_v2", "network/streets", "checks"):
        paths.update((MICRO / folder).glob("*.py"))
    return sorted(paths)


def freeze(root, inputs, mode="method1", metadata=None):
    root = Path(root)
    marker = root / ".method1-owned"
    if root.exists() and any(root.iterdir()):
        # This empty marker directory is created atomically before the first
        # lock write. A partial lock can then be written again after a stop.
        if ((not marker.is_dir() and {p.name for p in root.iterdir()} != {".queue.lock"}) or marker.is_symlink()
                or {p.name for p in root.iterdir()} - {marker.name, "lock.json.tmp", ".queue.lock"}):
            raise ValueError("start with an empty folder")
    root.mkdir(parents=True, exist_ok=True)
    marker.mkdir(exist_ok=True)
    sync_dir(root)
    sources = [METHOD, *code_files(), binary(), *map(Path, inputs.values())]
    lock = {"status": "ASSUMED", "source": "METHOD_1.md; SOFTWARE TEST",
            "mode": mode, "policy": POLICY, "repository": str(REPO), "maps_tried": 1, "created_ns": time.time_ns(),
            "inputs": {k: relative(v) for k, v in inputs.items()},
            "files": {relative(p): digest(p) for p in sources},
            "expectation": "delay ratio about 0.8; ACCEPTED likely; not a traffic claim"}
    lock.update(metadata or {})
    atomic(root / "lock.json", lock)
    return lock


def checked(root, allow_proof=False):
    root = Path(root)
    if any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("symbolic links are not allowed in owned outputs")
    lock = read(root / "lock.json")
    if lock["policy"] != POLICY:
        raise ValueError("settings differ from frozen method 1")
    if lock["mode"] != "method1" and not allow_proof:
        raise ValueError("proof runs cannot enter a judgement")
    if lock["mode"] not in ("method1", "proof"):
        raise ValueError("unknown run mode")
    for path, expected in lock["files"].items():
        if digest(resolve(path)) != expected:
            raise ValueError("file changed after lock: " + path)
    if {relative(p) for p in code_files()} - lock["files"].keys():
        raise ValueError("code added after lock")
    return lock


def resources(root):
    """free reports MiB; disk requirement is 2.5 decimal GB."""
    done = subprocess.run(["free", "-m"], check=True, capture_output=True, text=True)
    line = next(row for row in done.stdout.splitlines() if row.startswith("Mem:"))
    available = int(line.split()[-1])
    disk = shutil.disk_usage(root).free
    if available < 3500 or disk <= 2_500_000_000:
        raise ResourceShortage(f"resources: available memory {available} MB, disk {disk} bytes")
    return {"available_memory_mb": available, "free_disk_bytes": disk}


def size(path):
    total = 0
    for p in Path(path).rglob("*"):
        try:
            info = p.stat()
        except FileNotFoundError:
            continue  # Another arm finished removing its owned raw file.
        if stat.S_ISREG(info.st_mode):
            total += info.st_size
    return total


def compress(source, target):
    """Keep exact bytes. XZ uses a larger dictionary for repeated road names."""
    source, target = Path(source), Path(target)
    tmp = target.with_name(target.name + ".tmp")
    opener = gzip.open if source.suffix == ".gz" else open
    with opener(source, "rb") as src, open(tmp, "wb") as dst:
        wrapper = (lzma.LZMAFile(dst, mode="wb", preset=6) if target.suffix == ".xz"
                   else gzip.GzipFile(filename="", fileobj=dst, mode="wb", mtime=0))
        with wrapper as zipped:
            shutil.copyfileobj(src, zipped)
        dst.flush()
        os.fsync(dst.fileno())
    os.replace(tmp, target)
    sync_dir(target.parent)
