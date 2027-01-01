"""Charge isolated and clock checks to the same experiment ceiling."""

from contextlib import contextmanager
import json
import time

from common import HERE, write_json


@contextmanager
def charge_check(name, timeout, path=None):
    path = path or HERE / 'evidence/state.json'
    state = json.loads(path.read_text()) if path.exists() else dict(elapsed_s=0, in_progress=None)
    if state.get('safety_in_progress'):
        state['elapsed_s'] += state['safety_in_progress']['ceiling_s']
        state['safety_in_progress'] = None
        write_json(path, state)
    if state['elapsed_s'] + timeout > 10800:
        raise RuntimeError('Insufficient remaining experiment budget for safety check')
    state['safety_in_progress'] = dict(name=name, ceiling_s=timeout)
    write_json(path, state)
    begun = time.monotonic()
    try:
        yield
    finally:
        seconds = time.monotonic() - begun
        state['elapsed_s'] += seconds
        state['safety_check_s'] = state.get('safety_check_s', 0) + seconds
        state['safety_in_progress'] = None
        write_json(path, state)
