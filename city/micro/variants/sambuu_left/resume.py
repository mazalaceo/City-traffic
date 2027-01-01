"""Resume the next declared block, releasing Python memory after each case."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study


def durable_save(path, data):
    """Flush data and the rename before acknowledging a checkpoint."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.part')
    payload = dict(data, checkpoint_writer_sha256=study.checksum(Path(__file__)))
    with temp.open('w') as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--budget', type=float, default=10800)
    parser.add_argument('--stage', choices=('block', 'prepare', 'case'), default='block')
    parser.add_argument('--track', choices=('D', 'N'))
    parser.add_argument('--family', type=int)
    parser.add_argument('--day', type=int)
    parser.add_argument('--offset', type=int, default=0)
    parser.add_argument('--case', choices=study.CASES[:-1])
    return parser.parse_args()


def main():
    args = arguments()
    # The measurement functions stay unchanged; the worker supplies disk saving.
    study.save = durable_save
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMBA_NUM_THREADS'):
        os.environ[name] = '1'
    prepared = study.EVIDENCE / 'prepared.json'
    if args.stage == 'prepare':
        audit = study.make_routes(args.data, args.track, args.family, args.day)
        study.save(prepared, dict(status='VERIFIED checked prepared routes',
            morning=[args.track,args.family,args.day], source_sha256=audit['source_route_sha256'],
            banned_sha256=study.checksum(study.WORK / 'banned.rou.xml'), scheduler_sha256=study.checksum(Path(__file__))))
        print('VERIFIED prepared routes in separate process', args.track, args.family, args.day, flush=True)
        return
    if args.stage == 'case':
        saved = json.loads(prepared.read_text())
        source, _ = study.demand(args.data, args.track, args.family, args.day)
        study.require(saved['morning'] == [args.track,args.family,args.day] and
                      saved['source_sha256'] == study.checksum(source / 'routes.rou.xml') and
                      saved['banned_sha256'] == study.checksum(study.WORK / 'banned.rou.xml'),
                      'Prepared routes belong to another morning or changed')
        study.run_one(args.data, (args.track,args.family,args.day,args.offset), args.case, 'city')
        return
    start = time.monotonic()
    records = [json.loads(p.read_text()) for pattern in ('city_*.json','local_*.json')
               for p in study.EVIDENCE.glob(pattern)]
    study.require(sum(r['scope'] == 'local' for r in records) == 6, 'Complete the six declared cut-outs first')
    study.require(all(r['fingerprint']['code'] == study.checksum(study.HERE / 'study.py') for r in records),
                  'Recorded simulation code differs')
    groups = defaultdict(dict)
    for r in records:
        if r['scope'] == 'city':
            groups[(r['track'],r['family'],r['day'],r['offset'])][r['case']] = r
    full = set(study.CASES[:-1])
    block = next((b for b in study.blocks_order() if set(groups[b]) != full), None)
    if block is None:
        print('VERIFIED all declared blocks already complete')
        return
    pending = [c for c in study.CASES[:-1] if c not in groups[block]]
    completed_times = [sum(r['seconds'] for r in cases.values()) for cases in groups.values() if set(cases) == full]
    remaining = args.budget - sum(r['seconds'] for r in records)
    estimate = max(completed_times, default=2000) * 1.1 * len(pending) / 4
    decision = dict(status='VERIFIED SOFTWARE TEST compute admission', block=list(block),
                    pending=pending, remaining_s=round(remaining,3), estimate_s=round(estimate,3),
                    admitted=remaining >= estimate, scheduler_sha256=study.checksum(Path(__file__)))
    study.save(study.EVIDENCE / 'admission.json', decision)
    if remaining < estimate:
        print('BUDGET: no further complete block admitted;', round(remaining), 's left; estimate', round(estimate), 's', flush=True)
        return
    track, family, day, offset = block
    base = [sys.executable, str(Path(__file__)), '--data', str(args.data), '--track', track,
            '--family', str(family), '--day', str(day), '--offset', str(offset)]
    study.memory_available()
    subprocess.run(base + ['--stage','prepare'], check=True, timeout=1190)
    for case in study.CASES[:-1]:
        subprocess.run(base + ['--stage','case','--case',case], check=True)
        from report import report
        report()
    print('VERIFIED matched block complete in separate processes:', block,
          round(time.monotonic()-start,3), 's', flush=True)


if __name__ == '__main__':
    main()
