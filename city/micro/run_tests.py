"""Run each micro test folder in a fresh Python process. Use -j 1 on a shared machine."""
import argparse
import ast
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PATTERNS = ("test_*.py", "*_test.py")


def discover(root):
    """Include empty tests directories so a missing suite is a failure."""
    suites = {}
    for folder, dirs, files in root.walk():
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        tests = sorted(f for f in files if any(Path(f).match(p) for p in PATTERNS))
        if tests or folder.name == "tests":
            suites[folder.relative_to(root)] = tests
    return dict(sorted(suites.items()))


def changes(root, revision):
    def git(*args):
        out = subprocess.check_output(["git", *args], cwd=root)
        return [Path(os.fsdecode(p)) for p in out.split(b"\0") if p]

    base = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", revision + "^{commit}"], cwd=root, text=True
    ).strip()
    tracked = git("diff", "--relative", "--no-renames", "--name-only", "-z", base, "--", ".")
    return set(tracked + git("ls-files", "-z", "--others", "--exclude-standard", "--", "."))


def imports(path):
    """Bare imports are common here because suites put sibling folders on sys.path."""
    tree = ast.parse(path.read_bytes(), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                yield item.name
        if isinstance(node, ast.ImportFrom):
            if node.module:
                yield node.module
            for item in node.names:
                yield f"{node.module}.{item.name}" if node.module else item.name


def select(root, suites, changed):
    if not changed:
        return {}
    suites = suites.copy()
    for p in changed:
        # A helper may be all that remains after deleting a folder's last test.
        if any(p.match(pattern) for pattern in PATTERNS) and (root / p.parent).is_dir():
            suites.setdefault(p.parent, [])
    if any(p.parent == Path(".") for p in changed):
        return suites
    # Connect source folders, including ones with no tests of their own.
    sources = set()
    for path in root.rglob("*.py"):
        p = path.relative_to(root)
        if not any(part.startswith(".") for part in p.parts):
            sources.add(p)
    owners = defaultdict(set)
    for p in sources | changed:
        if p.suffix == ".py":
            owners[p.stem].add(p.parent)
            owners[p.parent.name].add(p.parent)
    affected = {p.parent for p in changed}
    users = defaultdict(set)
    for p in sources:
        try:
            for module in imports(root / p):
                parts = module.split(".")
                candidates = owners[parts[-1]]
                local = p.parent.parent if p.parent.name == "tests" else p.parent
                if len(parts) == 1 and (p.parent in candidates or local in candidates):
                    continue  # a local file wins over namesakes in other suites
                for owner in candidates:
                    if len(parts) == 1 or parts[-2] == owner.name or parts[-1] == owner.name:
                        users[owner].add(p.parent)
        except SyntaxError:
            return suites  # let pytest report broken code
    for suite in suites:
        if suite.name == "tests":
            users[suite.parent].add(suite)
            users[suite].add(suite.parent)
    # A nested helper can be affected indirectly, through an import.
    todo = list(affected)
    while todo:
        folder = todo.pop()
        if folder not in suites and folder / "tests" not in suites:
            for parent in folder.parents:
                if parent in suites or parent / "tests" in suites:
                    users[folder].add(parent)
                    break
        for other in users[folder] - affected:
            affected.add(other)
            todo.append(other)
    return {s: suites[s] for s in sorted(suites) if s in affected}


def run(folder, files, quick):
    start = time.monotonic()
    if not files:
        return 0, 0, 1, 0, "No test files found"
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "results.xml"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NUMBA_CACHE_DIR=tmp, MPLCONFIGDIR=tmp,
                   OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", NUMBA_NUM_THREADS="1", MKL_NUM_THREADS="1")
        cmd = [sys.executable, "-m", "pytest", "-q", "-rfEs", "-p", "no:cacheprovider",
               f"--basetemp={tmp}/cases", f"--junitxml={report}"]
        if quick:
            cmd += ["-x", "--tb=short"]
        done = subprocess.run(cmd + files, cwd=folder, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors="replace")
        elapsed = time.monotonic() - start
        try:
            cases = ET.parse(report).findall(".//testcase")
        except (OSError, ET.ParseError):
            cases = []
        skipped = sum(c.find("skipped") is not None for c in cases)
        failed = sum(c.find("failure") is not None or c.find("error") is not None for c in cases)
        passed = len(cases) - skipped - failed
        if done.returncode or failed or not cases:
            return passed, skipped, failed or 1, elapsed, done.stdout or f"pytest exited {done.returncode}"
        return passed, skipped, failed, elapsed, ""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-j", "--jobs", type=int, default=2, help="parallel folders (default 2)")
    parser.add_argument("--quick", action="store_true", help="stop each folder at its first failure")
    parser.add_argument("--changed", metavar="REV", help="include edits since REV and their importers")
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    suites = discover(ROOT)
    if not suites:
        parser.error("no test folders found")
    if args.changed is not None:
        try:
            suites = select(ROOT, suites, changes(ROOT, args.changed))
        except subprocess.CalledProcessError:
            parser.error("cannot determine changed files")
        if not suites:
            print("No affected test folders.")
            return 0

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        jobs = {s: pool.submit(run, ROOT / s, files, args.quick) for s, files in suites.items()}
    width = max(6, max(len(str(s)) for s in jobs))
    errors = {}
    print(f"{'folder':<{width}}  passed  skipped  failed  seconds")
    for folder, job in jobs.items():
        passed, skipped, failed, seconds, log = job.result()
        print(f"{str(folder):<{width}}  {passed:6}  {skipped:7}  {failed:6}  {seconds:7.1f}")
        if failed:
            errors[folder] = log
    for folder, log in errors.items():
        print(f"\n--- {folder} ---\n{log}")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
