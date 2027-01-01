"""Small file helpers. All simulation output is a SOFTWARE TEST."""
import gzip
import hashlib
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get('DATA', Path.home() / 'data'))
BIN = Path('/usr/local/lib/python3.13/site-packages/sumo/bin')
TARGET = {'1010694249', '1428339672', '1428339663', '1428339670'}
MAIN = {'trunk', 'primary', 'secondary', 'tertiary'}


def opened(path, mode='rt'):
    return (gzip.open if str(path).endswith('.gz') else open)(path, mode, encoding='utf-8')


def blocks(path):
    """Yield the header and each complete top-level XML block, keeping exact text."""
    with opened(path) as f:
        header = []
        for line in f:
            header.append(line)
            if line.startswith('<net '):
                break
        yield '', ''.join(header)
        for line in f:
            match = re.match(r'    <(\w+)\b', line)
            tag = match[1] if match else ''
            if tag and not line.rstrip().endswith(('/>', f'</{tag}>')):
                part = [line]
                for more in f:
                    part.append(more)
                    if more.startswith(f'    </{tag}>'):
                        break
                line = ''.join(part)
            yield tag, line


def attrs(text):
    return dict(re.findall(r'([\w:.]+)="([^"]*)"', text.split('\n', 1)[0]))


def way(edge):
    m = re.match(r'-?(\d+)', edge)
    return m[1] if m else ''


def points(text):
    return [tuple(map(float, p.split(',')[:2])) for p in text.split()]


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for part in iter(lambda: f.read(1024 * 1024), b''):
            h.update(part)
    return h.hexdigest()


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.part')
    with tmp.open('w') as f:
        f.write(json.dumps(value, ensure_ascii=False, indent=1) + '\n')
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def xml_text(e):
    ET.indent(e, space='    ', level=1)
    return '    ' + ET.tostring(e, encoding='unicode').strip() + '\n'


def run(command, cwd, timeout=1200):
    result = subprocess.run([str(x) for x in command], cwd=cwd, capture_output=True,
                            text=True, timeout=timeout,
                            env=dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
                                     SUMO_HOME=str(BIN.parent), PROJ_LIB=str(BIN.parent/'data/proj')))
    if result.returncode:
        raise RuntimeError(result.stderr[-2400:] + result.stdout[-800:])
    return result
