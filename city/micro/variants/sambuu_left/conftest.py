"""Allow the documented test command from a cleaned checkout."""
from pathlib import Path


def pytest_configure(config):
    if config.option.basetemp:
        target = Path(config.option.basetemp).resolve()
        work = Path(__file__).resolve().parent / '.work'
        if target.is_relative_to(work):
            target.parent.mkdir(parents=True, exist_ok=True)
