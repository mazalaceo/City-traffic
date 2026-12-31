"""Signed distance accounting. Each term is metres driven minus progress along the trip."""
import math

from moves import limits, wrong_way

PARTS = ("small_start", "small_end", "blocked", "return", "rest")


def labels(net, path, jump, start, end, move):
    first, last = limits(net, path)
    n = len(path)
    if last < 0:
        first, last = (n+1)//2, (n+1)//2 - 1
    labels = [0 if k < first else 1 if k > last else 4 for k, a in enumerate(path)]
    # A return to the same junction encloses a loop. Do not infer a
    # closed path across a hypothetical connection between two nodes.
    seen = {}
    for k, a in enumerate(path):
        e = net.edges[a]
        if k-1 == jump:
            seen.clear()
        enters_at_node = not (k == 0 and start > 0 or k == jump+1 and move.skip_b > 0)
        leaves_at_node = not (k == n-1 and end < e.length or k == jump and move.skip_a > 0)
        if enters_at_node:
            seen.setdefault(e.start, k)
        if leaves_at_node and e.end in seen:
            for i in range(seen[e.end], k+1):
                labels[i] = 3
        if k and k-1 != jump and net.turns[path[k-1], a][2] in ("t", "T"):
            labels[k-1] = labels[k] = 3
    return labels


def split(net, supplied, fast, best=None):
    original, start, end = supplied
    source, target = net.edges[original[0]], net.edges[original[-1]]
    x, y = source.point(start)
    u, v = target.point(end)
    chord = math.hypot(u-x, v-y)
    hx, hy = (u-x)/(chord or 1), (v-y)/(chord or 1)
    full = net.length(original)
    driven = full - start - target.length + end
    path, jump, move = original, -2, None
    parts = [0.0]*5
    credit = 0.0
    if best:
        candidate, (saving, _, alternative, index, gap) = best
        baseline = full if fast[0] == original else net.length(fast[0])
        credit = max(0, min(saving, driven-chord, full-baseline+saving))
        if credit > 0:
            path, jump, move = alternative, index, candidate
            if move.near < 0:
                parts[3] += credit
            elif wrong_way(net, move, hx, hy):
                parts[2] += credit
            else:
                parts[4] += credit
            parts[4] += full - (baseline-saving) - credit
    groups = labels(net, path, jump, start, end, move)
    for k, a in enumerate(path):
        e = net.edges[a]
        length = e.length - (start if k == 0 else 0)
        if k == jump + 1:
            length -= move.skip_b
        if k == jump:
            length += gap - move.skip_a
            p, q = net.edges[path[k+1]].point(move.skip_b)
        elif k < len(path)-1:
            length += net.turns[a, path[k+1]][1]
            p, q = net.xy[e.end]
        else:
            length -= e.length - end
            p, q = u, v
        parts[groups[k]] += length - (p-x)*hx - (q-y)*hy
        x, y = p, q
    error = abs(sum(parts) + chord - driven)
    if error > 1e-5:
        raise ValueError(("accounting", error))
    return driven, chord, parts, credit, error
