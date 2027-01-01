"""Paired resampling with mornings kept together."""
import math

import numpy as np

# Four measures share the overall 5% false-BROKEN allowance.
ALPHA = 0.05 / 4


def quotient(a, b):
    # No evidence about a relative improvement when both sides have zero events.
    a, b = np.broadcast_arrays(a, b)
    result = np.divide(a, b, out=np.full(a.shape, np.inf), where=b != 0)
    return np.where((a == 0) & (b == 0), np.nan, result)


def resample(groups, draws=4000, seed=1, nested=True):
    if draws < 100:
        raise ValueError("use at least 100 bootstrap draws")
    arrays = [np.asarray(g, dtype=float) for g in groups]
    if not arrays or any(g.ndim != 2 or g.shape[1] != 2 or len(g) == 0 for g in arrays):
        raise ValueError("empty or malformed paired groups")
    if any(np.any(~np.isfinite(g)) or np.any(g < 0) for g in arrays):
        raise ValueError("counts must be finite and nonnegative")
    rng = np.random.default_rng(seed)
    if not nested:
        flat = np.concatenate(arrays)
        selected = flat[rng.integers(len(flat), size=(draws, len(flat)))].sum(axis=1)
        return quotient(selected[:, 0], selected[:, 1])
    total = np.zeros((draws, 2))
    sizes = {len(g) for g in arrays}
    if len(sizes) != 1:
        raise ValueError("use the same number of seeds for every morning")
    chosen = rng.integers(len(arrays), size=(draws, len(arrays)))
    for position in range(len(arrays)):
        for i, group in enumerate(arrays):
            mask = chosen[:, position] == i
            n = int(mask.sum())
            if n:
                picks = rng.integers(len(group), size=(n, len(group)))
                total[mask] += group[picks].sum(axis=1)
    return quotient(total[:, 0], total[:, 1])


def interval(samples):
    if np.any(np.isnan(samples)):
        return 0.0, math.inf
    ordered = np.sort(samples)
    low_index = int(0.05 * len(ordered))
    high_index = math.ceil(0.95 * len(ordered)) - 1
    return float(ordered[low_index]), float(ordered[high_index])


def randomization(groups, limit, seed=2, draws=1999):
    """One-sided sign-flip p values on morning totals, under symmetry."""
    differences = np.array([sum(a - limit * b for a, b in g) for g in groups])
    n = len(differences)
    observed = differences.sum()
    if n <= 12:
        bits = np.arange(2 ** n)[:, None] >> np.arange(n)
        samples = (1 - 2 * (bits & 1)) @ differences
        p_met = float(np.mean(samples <= observed + 1e-10))
        p_broken = float(np.mean(samples >= observed - 1e-10))
        return p_met, p_broken
    rng = np.random.default_rng(seed)
    signs = 2 * rng.integers(2, size=(draws, n)) - 1
    samples = signs @ differences
    p_met = (1 + int(np.sum(samples <= observed + 1e-10))) / (draws + 1)
    p_broken = (1 + int(np.sum(samples >= observed - 1e-10))) / (draws + 1)
    return p_met, p_broken


def decision(groups, low, high, limit, alpha=ALPHA):
    if len(groups) < 2 or any(sum(b for _, b in g) == 0 for g in groups):
        return "CANNOT TELL"
    p_met, p_broken = randomization(groups, limit)
    if high <= limit and p_met <= alpha:
        return "MET"
    if low > limit and p_broken <= alpha:
        return "BROKEN"
    return "CANNOT TELL"


def compare(groups, limit, draws=4000, seed=1, alpha=ALPHA):
    samples = resample(groups, draws, seed)
    simple = resample(groups, draws, seed, nested=False)
    low, high = interval(samples)
    simple_low, simple_high = interval(simple)
    sums = np.concatenate([np.asarray(g) for g in groups]).sum(axis=0)
    point = float(quotient(sums[0], sums[1]))
    answer = decision(groups, low, high, limit, alpha)
    width, simple_width = high - low, simple_high - simple_low
    width_ratio = None
    if (simple_width > 0 and math.isfinite(width)
            and math.isfinite(simple_width)):
        width_ratio = width / simple_width
    return {
        "ratio": point,
        "range90": [low, high],
        "simple_range90": [simple_low, simple_high],
        "width_ratio": width_ratio,
        "answer": answer,
        "mornings": len(groups),
        "runs": sum(map(len, groups)),
    }


def compare_delay(groups, limit, draws=4000, seed=1, alpha=ALPHA):
    """Groups contain (candidate lower, upper, control lower, upper)."""
    met_pairs = []
    broken_pairs = []
    for group in groups:
        met_group = []
        broken_group = []
        for candidate_low, candidate_high, control_low, control_high in group:
            if candidate_low > candidate_high or control_low > control_high:
                raise ValueError("reversed delay bounds")
            met_group.append((candidate_high, control_low))
            broken_group.append((candidate_low, control_high))
        met_pairs.append(met_group)
        broken_pairs.append(broken_group)
    met = compare(met_pairs, limit, draws, seed, alpha)
    broken = compare(broken_pairs, limit, draws, seed, alpha)
    answer = "CANNOT TELL"
    if met["answer"] == "MET":
        answer = "MET"
    elif broken["answer"] == "BROKEN":
        answer = "BROKEN"
    return {
        "for_met": met,
        "for_broken": broken,
        "ratio_bounds": [broken["ratio"], met["ratio"]],
        "range90": [broken["range90"][0], met["range90"][1]],
        "answer": answer,
    }
