"""Before the tests: build the small C++ counter once if it is missing (a built program is not stored in git)."""
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def pytest_configure(config):
    if not (HERE / "stand_probe").exists():
        subprocess.run(["sh", str(HERE / "build.sh")], check=True)
