"""VERIFIED reproduction of the published provisional base recipe."""
import os
from pathlib import Path
import subprocess
import sys
from common import HERE, NET, WORK, EVIDENCE, digest, save

EXPECTED = '800813b160da2530e9099961c1162dfc5e35862bd9ba3b29f47788d370e65392'


def main():
    target = WORK / 'v25x.net.xml.gz'
    folder = HERE.parent / 'junction_repair'
    command = [sys.executable, str(folder / 'apply_v25p.py'), str(NET), str(target),
               str(folder / 'provisional_v25p.json')]
    output = 'Existing file: checking content hash.'
    if not target.exists():
        (WORK / 'tmp').mkdir(exist_ok=True)
        result = subprocess.run(command, capture_output=True, text=True, timeout=1190,
                                env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1',
                                         TMPDIR=str(WORK / 'tmp'), OMP_NUM_THREADS='1',
                                         OPENBLAS_NUM_THREADS='1'))
        output = result.stdout + result.stderr
        if result.returncode:
            save(EVIDENCE / 'base.json', dict(status='VERIFIED reproduction FAILED',
                 output=output, usable_base='v25p', expected=EXPECTED))
            print('v25x reproduction FAILED; v25p only', output)
            return
    actual = digest(target, True)
    good = actual == EXPECTED
    save(EVIDENCE / 'base.json', dict(status='VERIFIED content hash comparison',
         source_content_sha256=digest(NET, True), expected=EXPECTED, actual=actual,
         matched=good, usable_base='v25x' if good else 'v25p',
         recipe='../junction_repair/apply_v25p.py + provisional_v25p.json',
         split_crossings_note='No joins in the published hash recipe', output=output))
    print(output.strip())
    print('v25x content SHA-256', actual, 'MATCH' if good else 'MISMATCH; v25p only')


if __name__ == '__main__':
    main()
