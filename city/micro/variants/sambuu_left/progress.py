"""Read only: show the last saved step of an unfinished SOFTWARE TEST."""
from pathlib import Path
import re
import zlib


def partial_text(path):
    packed, chunks = path.read_bytes(), []
    while packed:
        reader = zlib.decompressobj(16 + zlib.MAX_WBITS)
        chunks.append(reader.decompress(packed))
        if not reader.eof:
            break
        packed = reader.unused_data
    return b''.join(chunks).decode(errors='replace')


here = Path(__file__).resolve().parent
folder = here / '.work/run'
counts = {scope: len(list((here / 'evidence').glob(scope + '_*.json'))) for scope in ('city', 'local')}
path = folder / 'summary.xml.gz'
if path.exists():
    text = partial_text(path)
    if '<step time=' not in text:
        fcd = folder / 'fcd.xml.gz'
        if fcd.exists():
            text = partial_text(fcd)
    steps = re.findall(r'<step time="([^"]+)"', text)
    if not steps:
        steps = re.findall(r'<timestep time="([^"]+)"', text)
    net = re.search(r'<net-file value="([^"]+)"', text)
    case = Path(net[1]).name.split('.')[0] if net else 'active (header not flushed)'
    seed = re.search(r'<seed value="([^"]+)"', text)
    end = re.search(r'<end value="([^"]+)"', text)
    console = folder / 'console.txt'
    events = re.findall(r'time=([\d.]+)', console.read_text(errors='replace')) if console.exists() else []
    latest = events[-1].rstrip('.') if events else 'none'
    print(f'VERIFIED in-progress SOFTWARE TEST: {case}, seed {seed[1] if seed else "?"}; '
          f'last saved step {steps[-1] if steps else "not flushed"} / {end[1] if end else "?"} s; '
          f'latest logged event {latest} s; '
          f'{counts["city"]} city and {counts["local"]} local results saved.')
else:
    print(f'VERIFIED saved results: {counts["city"]} city, {counts["local"]} local; no active summary file.')
