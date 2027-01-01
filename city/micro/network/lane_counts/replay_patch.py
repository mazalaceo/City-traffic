"""Verify archived text patches without rebuilding any junction."""
import gzip
import hashlib
import json
from apply_text import apply
from common import DATA,HERE,save


def body_hash(path):
    h=hashlib.sha256()
    with gzip.open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def main():
    evidence={}
    (HERE/'work').mkdir(exist_ok=True)
    saved_path=HERE/'evidence/text_replay.json'
    saved=json.loads(saved_path.read_text()) if saved_path.exists() else {}
    for case in ('two','flare'):
        temporary=HERE/f'work/{case}.replayed.net.xml.gz'
        apply(DATA/'v25p/working.net.xml.gz',HERE/f'evidence/{case}.patch.json.gz',temporary)
        reference=HERE/f'work/{case}.full.net.xml.gz'
        expected=body_hash(reference) if reference.exists() else saved[case]['uncompressed_sha256']
        actual=body_hash(temporary)
        assert actual==expected,case
        evidence[case]=dict(uncompressed_sha256=actual,replay_matches=True,status='VERIFIED REVIEW ONLY; candidate unsafe')
        temporary.unlink()
        print(case,'VERIFIED archived text replay matches full candidate',flush=True)
    save(HERE/'evidence/text_replay.json',evidence)


if __name__=='__main__':
    main()
