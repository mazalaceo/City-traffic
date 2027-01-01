"""Freeze later-map inputs and import immutable reference evidence."""
from pathlib import Path
import gzip
import shutil
from xml.etree import ElementTree as ET
from .common import REPO, METHOD, POLICY, SEEDS, atomic, checked, digest, freeze, read, relative, resolve


def edge_ids(path):
    opener = gzip.open if str(path).endswith('.gz') else open
    result = set()
    with opener(path, 'rb') as stream:
        for _, item in ET.iterparse(stream):
            if item.tag == 'edge' and not item.get('id', '').startswith(':'):
                result.add(item.get('id'))
            item.clear()
    return result


def validate_reference(root):
    root = Path(root).resolve()
    origin = read(root / 'lock.json')
    policy = dict(origin.get('policy', {}))
    policy.pop('maps_tried', None)
    if origin.get('mode') != 'method1' or policy != POLICY:
        raise ValueError('reference must be a completed method-1 comparison')
    base = Path(origin.get('repository', REPO))
    for name, expected in origin['files'].items():
        if digest(base / name) != expected:
            raise ValueError('reference source or map changed after lock')
    verdict = read(root / 'result.json')
    if verdict['lock_sha256'] != digest(root / 'lock.json'):
        raise ValueError('reference judgement lock changed')
    for name, expected in verdict['files'].items():
        if digest(root / name) != expected:
            raise ValueError('reference evidence changed')
    for seed in SEEDS:
        run = root / f'seed_{seed}/F'
        done = read(run / 'complete.json')
        if done['seed'] != seed or done['days'] != 12:
            raise ValueError('reference must contain all 20 completed F arms')
        for name, expected in done['files'].items():
            if digest(run / name) != expected:
                raise ValueError('reference completed arm changed')
        for day in (10, 11, 12):
            receipt = read(run / f'day_{day:03d}/receipt.json')
            expected_lock = read(run / 'import.json')['lock_sha256'] if (run / 'import.json').exists() else digest(root / 'lock.json')
            if receipt['lock_sha256'] != expected_lock:
                raise ValueError('reference receipt lock mismatch')
            for name, expected in receipt['files'].items():
                if digest(run / f'day_{day:03d}' / name) != expected:
                    raise ValueError('reference receipt output changed')
    return origin


def configure(root, inputs, proof, reference, net_new, maps_tried):
    if type(maps_tried) is not int or maps_tried < 1:
        raise ValueError('maps-tried must be positive')
    if net_new:
        if edge_ids(net_new) != edge_ids(inputs['net_D']):
            raise ValueError('new map must use the same ordinary road names as v25p')
        inputs['net_D'] = Path(net_new).resolve()
    source = None
    if reference:
        if proof:
            raise ValueError('proof cannot import reference arms')
        source = validate_reference(reference)
        if maps_tried <= source.get('maps_tried', 1):
            raise ValueError('maps-tried must include this additional comparison')
        origin_base = Path(source.get('repository', REPO))
        for key in ('net_F', 'full_F', 'full_D', 'translation'):
            old = origin_base / source['inputs'][key]
            if digest(inputs[key]) != digest(old):
                raise ValueError('reference inputs do not match this demand and reference map')
        for name, expected in source['files'].items():
            if name.startswith('city/micro/learn/') and '/sequences/' not in name:
                if digest(REPO / name) != expected:
                    raise ValueError('reference learner code differs')
    metadata = {'maps_tried': maps_tried}
    if reference or net_new:
        metadata['expectation'] = 'UNKNOWN for this map; no directional expectation; frozen Method 1 pass rules'
    if reference:
        metadata['reference'] = str(Path(reference).resolve())
        metadata['reference_lock_sha256'] = digest(Path(reference) / 'lock.json')
        metadata['reference_result_sha256'] = digest(Path(reference) / 'result.json')
    return freeze(root, inputs, 'proof' if proof else 'method1', metadata)


def import_reference(root, seed, lock):
    from .make import records
    root = Path(root)
    source = Path(lock['reference'])
    if digest(source / 'lock.json') != lock['reference_lock_sha256'] or digest(source / 'result.json') != lock['reference_result_sha256']:
        raise ValueError('reference provenance changed')
    a, ta = records(source / f'seed_{seed}/F.trips.xml.gz')
    b, tb = records(root / f'seed_{seed}/F.trips.xml.gz')
    if a != b or ta != tb:
        raise ValueError('reference cars, departures or ends differ')
    target = root / f'seed_{seed}/F'
    if target.exists():
        if not (target / 'import.json').exists():
            raise ValueError('cannot overwrite an existing F arm')
        return
    temp = target.with_name('F.importing')
    if temp.exists():
        shutil.rmtree(temp)
    shutil.copytree(source / f'seed_{seed}/F', temp)
    atomic(temp / 'import.json', {'source': str(source), 'seed': seed,
        'lock_sha256': digest(source / 'lock.json'), 'result_sha256': digest(source / 'result.json')})
    temp.rename(target)
