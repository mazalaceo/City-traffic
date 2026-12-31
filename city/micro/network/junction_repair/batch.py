"""Run the prepared cases sequentially. Each SUMO invocation has its own time limit."""
import sys
from pathlib import Path

from judge import FIRST, LAST, CARRY, OTHER
from measure import run


def batch(work, step):
    if step == "base":
        cases = [(p, "base") for p in (1, 10, 9, 2, 6, 8, 11, 3, 4, 5, 7, 12)]
    elif step == "selection":
        cases = [(p, "trial") for p in CARRY]
        cases += [(p, name) for p, names in OTHER.items() for name in names]
    elif step == "holdout":
        cases = [(p, name) for p in CARRY for name in ("base", "trial")]
    else:
        raise ValueError(step)
    for p, name in cases:
        path = work / str(p) / name
        for seed in LAST if step == "holdout" else FIRST:
            run(path, seed)


if __name__ == "__main__":
    batch(Path(sys.argv[1]), sys.argv[2])
