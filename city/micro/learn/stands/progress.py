"""Read small progress files without starting or changing a simulation."""
import json
from pathlib import Path


def progress(root):
    runs = root/'spread'
    done = list(runs.glob('*/verified.json'))
    result = dict(saved=len(done),planned=15,active=[],
                  owned_mb=round(sum(p.stat().st_size for p in root.rglob('*') if p.is_file())/1_000_000,2))
    for folder in sorted(runs.iterdir()):
        if not folder.is_dir() or (folder/'verified.json').exists() or not (folder/'console.txt').exists():
            continue
        current = dict(run=folder.name,phase='checking' if (folder/'result.json').exists() else 'simulation')
        raw = folder/'spans.tsv'
        if raw.exists():
            with raw.open('rb') as stream:
                stream.seek(max(0,raw.stat().st_size-2048))
                rows = stream.read().decode().splitlines()
            times = [float(row.split('\t')[4]) for row in rows[1:] if len(row.split('\t'))==6]
            current['reader_through_s'] = max(times) if times else None
        result['active'].append(current)
    return result


if __name__ == '__main__':
    print(json.dumps(progress(Path(__file__).resolve().parent),sort_keys=True))
