"""Exercise the command in a tiny independent tree with deliberately clashing names."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


@pytest.fixture
def tree(tmp_path):
    script = Path(__file__).resolve().parents[2] / "run_tests.py"
    root = tmp_path / "city" / "micro"
    root.mkdir(parents=True)
    shutil.copy(script, root)
    return root


def write(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def command(root, *args):
    return subprocess.run([sys.executable, str(root / "run_tests.py"), *args], cwd=root.parent,
                          capture_output=True, text=True)


def test_isolation_and_counts(tree):
    for folder in ("one", "one/sub/tests"):
        write(tree, folder + "/helper.py", f"value = '{folder}'")
        write(tree, folder + "/test_same.py", f"""import helper
import pytest

def test_right_helper():
    assert helper.value == '{folder}'

@pytest.mark.skip(reason='sample skip')
def test_skipped():
    pass
""")
    done = command(tree)
    assert done.returncode == 0, done.stderr + done.stdout
    assert [line.split()[:-1] for line in done.stdout.splitlines()[1:]] == [
        ["one", "1", "1", "0"], ["one/sub/tests", "1", "1", "0"]]


@pytest.mark.parametrize("summary", ["", "-rs"])
def test_empty_bad_and_failed_folders(tree, monkeypatch, summary):
    # A caller can ask pytest to summarise only skips. Failed cases still need names.
    monkeypatch.setenv("PYTEST_ADDOPTS", os.environ.get("PYTEST_ADDOPTS", "") + " " + summary)
    write(tree, "empty/tests/helper.py", "")
    write(tree, "none/test_empty.py", "")
    write(tree, "broken/test_bad.py", "def incomplete(")
    write(tree, "fail/test_one.py", "def test_a(): assert False\ndef test_b(): assert False")
    done = command(tree, "--quick", "-j", "1")
    assert done.returncode == 1
    assert [line.split()[:-1] for line in done.stdout.splitlines()[1:5]] == [
        [name, "0", "0", "1"] for name in ("broken", "empty/tests", "fail", "none")]
    assert "SyntaxError" in done.stdout and "FAILED" in done.stdout
    assert command(tree, "--jobs", "0").returncode != 0


def commit_tree(tree):
    def git(*args):
        subprocess.run(["git", *args], cwd=tree, capture_output=True, check=True)

    git("init")
    git("add", ".")
    git("-c", "user.email=test@example.invalid", "-c", "user.name=test", "commit", "-m", "base")


def test_changed_includes_indirect_importers(tree):
    for name in ("base/tests", "other", "client/tests", "next"):
        write(tree, name + "/test_a.py", "def test_a(): pass")
    write(tree, "base/source.py", "value = 1")
    write(tree, "client/middle.py", "from base.source import value")
    write(tree, "next/main.py", "import middle as m")
    commit_tree(tree)
    assert "No affected" in command(tree, "--changed", "HEAD").stdout
    write(tree, "base/source.py", "value = 2")
    done = command(tree, "--changed", "HEAD", "-j", "1")
    assert done.returncode == 0, done.stderr + done.stdout
    assert [line.split()[0] for line in done.stdout.splitlines()[1:]] == ["base/tests", "client/tests", "next"]
    assert command(tree, "--changed", "missing").returncode != 0


def test_nested_importer_and_deleted_suite(tree):
    for name in ("base/tests", "client/tests", "unrelated"):
        write(tree, name + "/test_a.py", "def test_a(): pass")
    write(tree, "base/source.py", "value = 1")
    write(tree, "client/inner/helper.py", "from base.source import value")
    write(tree, "unrelated/helper.py", "value = 2")
    commit_tree(tree)
    write(tree, "base/source.py", "value = 2")
    done = command(tree, "--changed", "HEAD", "-j", "1")
    assert done.returncode == 0
    assert [line.split()[0] for line in done.stdout.splitlines()[1:]] == ["base/tests", "client/tests"]
    (tree / "unrelated/test_a.py").unlink()
    done = command(tree, "--changed", "HEAD", "-j", "1")
    assert done.returncode == 1 and "unrelated" in done.stdout and "No test files" in done.stdout
