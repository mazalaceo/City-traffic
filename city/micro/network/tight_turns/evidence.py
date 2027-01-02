"""Persist the tiny-test evidence immediately after every completed run."""
import json
import os

from inventory import HERE, digest

(HERE/'work').mkdir(exist_ok=True)                        # a fresh copy of the project does not have it


def provenance(command, net, routes):
    """Keep the exact tiny-test command and hashes, alongside its measurements."""
    return dict(command=command,map_sha256=digest(net),routes_sha256=digest(routes),
                code_sha256={p:digest(HERE/p) for p in
                             ('test_mechanism.py','test_narrow_paths.py','test_body_boundary.py',
                              'evidence.py','inventory.py','laboratory.py','run_tests.py')})


def save(name, rows):
    path = HERE/name
    temporary = path.with_suffix('.tmp')
    with open(temporary,'w') as f:
        json.dump(rows,f,indent=2)
        f.write('\n'); f.flush(); os.fsync(f.fileno())
    temporary.replace(path)
