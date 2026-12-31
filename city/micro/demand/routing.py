"""Static paths only. Keep the legal turn table separate from the fast search."""
import ctypes as ct
from pathlib import Path

import numpy as np
from scipy.sparse.csgraph import dijkstra


class Router:
    def __init__(self, turns):
        self.turns = turns
        self.lib = ct.CDLL(str(Path(__file__).with_name("paths.so").resolve()))
        integer, pointer = ct.c_int, ct.c_void_p
        ids = np.ctypeslib.ndpointer(np.int32, ndim=1, flags="C_CONTIGUOUS")
        costs = np.ctypeslib.ndpointer(np.int64, ndim=1, flags="C_CONTIGUOUS")
        self.lib.build.argtypes = [integer, integer, ids, ids, costs]
        self.lib.build.restype = pointer
        self.lib.routes.argtypes = [pointer, integer, ids, ids, ids, ids, integer]
        self.lib.count_cars.argtypes = [integer, ids, ids, ids, integer, ids]
        self.lib.count_cars.restype = None
        self.lib.release.argtypes = [pointer]
        self.lib.release.restype = None
        table = turns.tocoo()
        self.handle = self.lib.build(len(turns.indptr)-1, turns.nnz, table.row, table.col, table.data)

    def close(self):
        self.lib.release(self.handle)
        self.handle = None

    def batch(self, start, end):
        if not 0 < len(start) == len(end) <= 25000:
            raise ValueError("invalid batch size")
        for a in (start, end):
            if a.min() < 0 or a.max() >= self.turns.shape[0]:
                raise ValueError("unknown street")
        offsets = np.empty(len(start) + 1, np.int32)
        size = len(start) * 120
        while True:
            path = np.empty(size, np.int32)
            result = self.lib.routes(self.handle, len(start), start, end, offsets, path, size)
            if result < 0:
                raise ValueError("no route")
            if result:
                break
            size *= 2
        return offsets, path[:offsets[-1]]


def check_routes(turns, start, end, offsets, path):
    if (len(offsets) != len(start) + 1 or offsets[0] != 0 or offsets[-1] != len(path)
            or np.any(np.diff(offsets) < 2) or np.any(path < 0) or np.any(path >= turns.shape[0])):
        raise ValueError("route bounds")
    if not (np.array_equal(path[offsets[:-1]], start) and
            np.array_equal(path[offsets[1:] - 1], end)):
        raise ValueError("route ends")
    # Ignore the join between successive cars.
    cost = np.asarray(turns[path[:-1], path[1:]]).ravel()
    cost[offsets[1:-1] - 1] = 0
    if np.count_nonzero(cost) != len(path) - len(start):
        raise ValueError("illegal turn")
    return np.add.reduceat(cost, offsets[:-1])


def count_cars(router, nodes, offsets, path):
    counts = np.zeros(int(nodes.max()) + 1, np.int32)
    router.lib.count_cars(len(offsets)-1, offsets, path, nodes, len(counts), counts)
    return counts


def loads(router, nodes, start, end, record=None):
    checked = transitions = comparisons = 0
    counts = np.zeros(int(nodes.max()) + 1, np.int64)
    for i in range(0, len(start), 25000):
        a, b = start[i:i+25000], end[i:i+25000]
        offsets, path = router.batch(a, b)
        times = check_routes(router.turns, a, b, offsets, path)
        if dijkstra(router.turns, indices=int(a[0]))[b[0]] != times[0]:
            raise ValueError("shortest time mismatch")
        counts += count_cars(router, nodes, offsets, path)
        checked += len(offsets) - 1
        transitions += len(path) - len(a)
        comparisons += 1
    if checked != len(start) or len(start) != len(end):
        raise ValueError("incomplete batch")
    if record is not None:
        record.update(routes=checked, turns=transitions, scipy_comparisons=comparisons)
    return counts
