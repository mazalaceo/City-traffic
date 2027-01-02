"""Small file helpers. Map elements keep their original text."""
import gzip
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT / 'work' / 'one_way'
BIN = Path('/usr/local/lib/python3.13/site-packages/sumo/bin')
PREFIXES = ('-1526814848', '-1321626623', '-1526720477', '-1513454028')


def opened(path, mode='rt'):
    return (gzip.open if str(path).endswith('.gz') else open)(path, mode, encoding='utf-8', newline='')


def attrs(text):
    return dict(re.findall(r'([\w:.-]+)="([^"]*)"', text.split('>', 1)[0]))


def replace(text, name, value):
    out, n = re.subn(r'\b' + re.escape(name) + r'="[^"]*"', lambda m: f'{name}="{value}"', text, count=1)
    if n != 1:
        raise ValueError('missing attribute ' + name)
    return out


def blocks(path):
    """Header and top-level XML elements, including whitespace, byte for byte."""
    head, parts = [], []
    with opened(path) as f:
        for line in f:
            head.append(line)
            if line.startswith('<net '):
                break
        else:
            raise ValueError('not a SUMO network')
        for line in f:
            match = re.match(r'    <(\w+)\b', line)
            tag = match[1] if match else ''
            if tag and not line.rstrip().endswith(('/>', f'</{tag}>')):
                more = [line]
                for line in f:
                    more.append(line)
                    if line.startswith(f'    </{tag}>'):
                        break
                line = ''.join(more)
            parts.append((tag, line))
    return ''.join(head), parts


def write_map(path, head, parts):
    path = Path(path)
    if path.exists():
        raise ValueError('refusing to overwrite ' + str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    with open(temp, 'wb') as f:
        if str(path).endswith('.gz'):
            with gzip.GzipFile(filename='', fileobj=f, mode='wb', mtime=0) as z:
                z.write(head.encode())
                for _, text in parts:
                    z.write(text.encode())
        else:
            f.write(head.encode())
            for _, text in parts:
                f.write(text.encode())
    temp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
    temp.replace(path)


def memory():
    while True:
        result = subprocess.check_output(['free', '-m'], text=True)
        if int(result.splitlines()[1].split()[-1]) >= 4000:
            return result
        print('Waiting for 4000 MB available memory', flush=True)
        time.sleep(30)


def run(command, folder, timeout=1200):
    """One process, bounded time, no changes to other processes."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'memory.txt').write_text(memory())
    save(folder / 'command.json', [str(x) for x in command])
    env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', NUMBA_NUM_THREADS='1')
    with open(folder / 'console.txt', 'w') as out:
        subprocess.run([str(x) for x in command], cwd=folder, env=env, stdout=out,
                       stderr=subprocess.STDOUT, check=True, timeout=timeout)
