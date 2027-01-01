"""Keep lossless compressed city XML; preserve original-byte fingerprints."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil

from counter import digest, save


def pack(root):
    if not json.loads((root/'validation.json').read_text())['passed']:
        raise ValueError('comparison has not passed')
    manifest = json.loads((root/'packed.json').read_text()) if (root/'packed.json').exists() else {}
    for method in ('plain','pipe','libsumo'):
        for name in ('tripinfo.xml','vehroute.xml'):
            path = root/method/name
            compressed = Path(str(path)+'.gz')
            key = f'{method}/{name}'
            if path.exists():
                temporary = Path(str(compressed)+'.part')
                original = digest(path)
                if key in manifest and manifest[key]['original_sha256'] != original:
                    raise ValueError('original XML changed')
                with path.open('rb') as incoming, gzip.open(temporary,'wb',compresslevel=1) as outgoing:
                    shutil.copyfileobj(incoming,outgoing)
                temporary.replace(compressed)
            else:
                original = manifest[key]['original_sha256']
                if digest(compressed) != manifest[key]['gzip_sha256']:
                    raise ValueError('compressed XML changed')
            with gzip.open(compressed,'rb') as stream:
                if hashlib.file_digest(stream,'sha256').hexdigest() != original:
                    raise ValueError('compression changed original bytes')
            manifest[key] = dict(original_sha256=original,
                                              gzip_sha256=digest(compressed),bytes=compressed.stat().st_size)
            save(root/'packed.json',manifest)
            if path.exists():
                path.unlink()
    print('VERIFIED lossless XML:',len(manifest),'files;',sum(r['bytes'] for r in manifest.values()),'compressed bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    pack(parser.parse_args().folder)
