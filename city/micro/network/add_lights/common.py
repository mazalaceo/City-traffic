"""VERIFIED file helpers; text blocks follow reported_lights/common.py."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get('DATA_ROOT', str(Path.home() / 'data')))
NET = DATA / 'v25p/working.net.xml.gz'
WORK = HERE / 'work'
EVIDENCE = HERE / 'evidence'


def opened(path, mode='rt'):
    return (gzip.open if str(path).endswith('.gz') else open)(path, mode)


def digest(path, content=False):
    h = hashlib.sha256()
    with (opened(path, 'rb') if content else open(path, 'rb')) as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(part)
    return h.hexdigest()


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(path.suffix + '.part')
    with part.open('w') as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    part.replace(path)


def attrs(text):
    return dict(re.findall(r'([\w:.]+)="([^"]*)"', text.split('\n', 1)[0]))


def blocks(path):
    with opened(path) as stream:
        head = []
        for line in stream:
            head.append(line)
            if line.startswith('<net '):
                break
        yield 'header', ''.join(head)
        for line in stream:
            tag = ''
            if line.startswith('    <') and not line.startswith(('    </', '    <!')):
                tag = re.match(r'\s*<(\w+)', line)[1]
                end = f'</{tag}>'
                if not line.rstrip().endswith(('/>', end)):
                    part = [line]
                    for more in stream:
                        part.append(more)
                        if more.startswith('    ' + end):
                            break
                    line = ''.join(part)
            yield tag, line


def elements(path):
    with opened(path, 'rb') as stream:
        context = ET.iterparse(stream, events=('start', 'end'))
        _, root = next(context)
        depth = 0
        for event, e in context:
            depth += 1 if event == 'start' else -1
            if depth == 0:
                yield e
                root.clear()


def settings(path):
    with open(path) as stream:
        head = stream.read(16000)
    match = re.search(r'<sumoConfiguration\b.*?</sumoConfiguration>', head, re.S)
    if match is None:
        raise ValueError('Missing source configuration')
    return {e.tag: e.get('value') for group in ET.fromstring(match[0]) for e in group}
