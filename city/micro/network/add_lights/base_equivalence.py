"""VERIFIED whether provisional base drawing edits reach any kept cut-out."""
from itertools import zip_longest
import json
from common import EVIDENCE, NET, WORK, attrs, blocks, digest, save


def key(tag, text):
    a = attrs(text)
    if tag == 'connection':
        return (tag,) + tuple(a.get(k) for k in ('from','to','fromLane','toLane'))
    return tag, a.get('id')


def main():
    base = json.loads((EVIDENCE / 'base.json').read_text())
    if not base.get('matched'):
        save(EVIDENCE / 'base_equivalence.json', dict(status='VERIFIED v25p only', passed=True, base='v25p'))
        print('No reproduced v25x; local tests use v25p only.')
        return
    kept = set()
    for report in ('R16','R28','R40','R43'):
        kept.update(key(t,s) for t,s in blocks(EVIDENCE / (report+'.net.xml.gz')) if t not in ('','header'))
    changed, hits = [], []
    for old,new in zip_longest(blocks(NET), blocks(WORK / 'v25x.net.xml.gz')):
        if old == new:
            continue
        if old is None or new is None or key(*old) != key(*new):
            raise ValueError('Base structure changed; cannot prove cut-out equivalence')
        k = key(*old)
        changed.append(k)
        if k in kept:
            hits.append(k)
    record = dict(status='VERIFIED full-map block comparison', passed=not hits,
                  changed_blocks=changed, changed_blocks_in_cuts=hits,
                  v25p_content_sha256=digest(NET,True), v25x_content_sha256=digest(WORK/'v25x.net.xml.gz',True),
                  interpretation='No provisional drawing edit reaches a retained cut-out element' if not hits else
                                 'Cut-out equivalence not proved; do not transfer local results to v25x')
    save(EVIDENCE / 'base_equivalence.json', record)
    print('Local v25p/v25x equivalence', 'PASS' if not hits else 'FAIL', len(changed), 'changed blocks;', len(hits), 'in cut-outs')


if __name__ == '__main__':
    main()
