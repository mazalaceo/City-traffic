"""VERIFIED bounded, serial process execution and exact-input resume records."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time
from common import HERE, WORK, EVIDENCE, digest, save
import sumo

SUMO = Path(sumo.SUMO_HOME) / 'bin/sumo'
ENV = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', NUMBA_NUM_THREADS='1',
           PYTHONDONTWRITEBYTECODE='1')


def memory():
    while True:
        result = subprocess.run(['free', '-m'], capture_output=True, text=True, check=True)
        available = int(next(l for l in result.stdout.splitlines() if l.startswith('Mem:')).split()[-1])
        if available >= 4000:
            return available
        print('WAIT: available memory', available, 'MB; need 4000 MB', flush=True)
        time.sleep(30)


def code_hash():
    import hashlib
    h = hashlib.sha256()
    for p in sorted(HERE.glob('*.py')) + sorted(HERE.glob('*.cpp')) + [HERE / 'PLAN.md']:
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def run(command, folder, key, timeout=1190):
    folder.mkdir(parents=True, exist_ok=True)
    lockfile = WORK / 'simulation.lock'
    with lockfile.open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        available = memory()
        save(EVIDENCE / 'active.json', dict(status='VERIFIED run starting', key=key,
             started_utc=time.time(), deadline_s=timeout))
        started = time.monotonic()
        with (folder / 'console.txt').open('w') as stream:
            try:
                done = subprocess.run([str(v) for v in command], stdout=stream, stderr=subprocess.STDOUT,
                                      timeout=timeout, env=ENV)
                status = dict(returncode=done.returncode, timed_out=False)
            except subprocess.TimeoutExpired:
                status = dict(returncode=None, timed_out=True)
        status.update(elapsed_s=round(time.monotonic() - started, 3), available_mb=available)
        save(EVIDENCE / 'active.json', dict(status='VERIFIED run finished', key=key, **status))
        return status


def warnings(path):
    from collections import Counter
    return Counter(line for line in Path(path).read_text().splitlines() if line.startswith(('Warning:', 'Error:')))
