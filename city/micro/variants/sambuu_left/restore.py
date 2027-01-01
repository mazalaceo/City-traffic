"""Recreate exact saved maps, including gzip timestamps; no traffic run."""
import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study


def restore(data, out, verify_only=False):
    manifest = json.loads((study.EVIDENCE / 'build.json').read_text())
    headers = json.loads((study.EVIDENCE / 'gzip_headers.json').read_text())
    source = data / 'v25p/working.net.xml.gz'
    study.require(study.checksum(source) == manifest['source_sha256'], 'Source map fingerprint differs')
    out.mkdir(parents=True, exist_ok=True)
    original = ET.parse(study.EVIDENCE / 'source.local.xml').getroot()
    results = {}
    for case in study.CASES:
        patch = json.loads((study.EVIDENCE / f'{case}.patch.json').read_text())
        changes = {(r['key'][0], tuple(r['key'][1]) if r['key'][0] == 'connection' else r['key'][1]): r['text']
                   for r in patch['replacements']}
        city = out / f'{case}.net.xml.gz'
        proof = study.materialize(source, city, changes)
        # Gzip stores the creation time. Preserve it to reproduce the byte fingerprint.
        with city.open('r+b') as stream:
            stream.seek(4)
            stream.write(bytes.fromhex(headers[city.name]['mtime_hex']))
        study.require(study.checksum(city) == manifest['cases'][case]['city_sha256'], 'City map packing differs')
        local = out / f'{case}.local.xml'
        study.write_xml(local, study.modify(original, case))
        study.require(study.checksum(local) == manifest['cases'][case]['local_sha256'], 'Local map differs')
        results[case] = dict(**proof, city_and_local_fingerprints_match=True)
        if verify_only:
            city.unlink()
            local.unlink()
        print('VERIFIED restored', case, 'city and local fingerprints match; outside bytes identical', flush=True)
    study.write_xml(out / 'original.local.xml', original)
    (out / 'edges.txt').write_text('\n'.join(e.get('id') for e in original.findall('edge')) + '\n')
    study.save(study.EVIDENCE / 'restore.json', results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=study.WORK)
    parser.add_argument('--verify-only', action='store_true', help='Remove each recreated pair after verification')
    args = parser.parse_args()
    restore(args.data, args.out, args.verify_only)
