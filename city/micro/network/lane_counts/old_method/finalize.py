"""Build both full-map text patches, with an independent untouched-byte proof."""
import gzip
import hashlib
import json
from common import DATA,HERE,attrs,blocks,digest,save
from patch import WORK,edges,junction_of,prepare,transplant
import flare


def untouched(path,info):
    target=set(info['target_edges'])
    affected=set(info['affected_junctions'])
    ends={}
    h=hashlib.sha256();size=0;count=0
    for tag,text in blocks(path):
        a=attrs(text)
        if tag=='edge' and not a.get('function'):
            ends[a['id']]=(a['from'],a['to'])
        node=junction_of(tag,a,ends) if tag in ('junction','connection') or tag=='edge' and a.get('function') else None
        if tag=='edge' and (a.get('id') in target or a.get('id')==flare.TAIL):
            continue
        if node in affected:
            continue
        value=text.encode();h.update(value);size+=len(value);count+=1
    return dict(sha256=h.hexdigest(),bytes=size,blocks=count)


def main():
    source=DATA/'v25p/working.net.xml.gz'
    for case in ('two','flare'):
        admission=json.loads((HERE/f'evidence/{case}_checks.json').read_text())
        assert admission['candidate_sha256']==digest(WORK/f'{case}.net.xml'),case+' stale checks'
        # Exporting a failed drawing is allowed for review; study.py still blocks it.
        original,drawn,target=prepare(case)
        out=WORK/f'{case}.full.net.xml.gz'
        info=transplant(original,drawn,target,source,out,case)
        a,b=untouched(source,info),untouched(out,info)
        assert a==b,(case,a,b)
        report=dict(status='VERIFIED independently read input/output; SOFTWARE TEST',case=case,admitted=admission['admitted'],review_only=True,
                    source='v25p/working.net.xml.gz',source_sha256=digest(source),candidate_sha256=digest(out),
                    unchanged_before=a,unchanged_after=b,**info)
        save(HERE/f'evidence/{case}_bytes.json',report)
        print(case,'VERIFIED untouched bytes',a['bytes'],'SHA256',a['sha256'],flush=True)


if __name__=='__main__':
    main()
