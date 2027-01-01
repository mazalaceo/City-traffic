"""Apply an archived text patch for review. This does not admit it for simulation."""
import argparse
import gzip
import json
from common import attrs,blocks,digest,opened
from patch import junction_of


def apply(source,patch_path,out):
    with gzip.open(patch_path,'rt') as f:
        patch=json.load(f)
    if digest(source)!=patch['source_sha256']:
        raise ValueError('Patch input checksum differs')
    replacements={(r['kind'],r['id']):r['text'] for r in patch['replacements']}
    existing={attrs(text)['id'] for tag,text in blocks(source) if tag=='junction'}
    new_nodes={i for kind,i in replacements if kind=='junction' and i not in existing}
    placed=set();ends={}
    def insert(f,kind):
        for node in sorted(new_nodes):
            key=(kind,node)
            if key in replacements and key not in placed:
                f.write(replacements[key]);placed.add(key)
    with opened(out,'wt') as f:
        for tag,text in blocks(source):
            a=attrs(text)
            if tag=='edge' and not a.get('function'):
                insert(f,'edge')
                ends[a['id']]=(a['from'],a['to'])
            if tag=='connection':
                insert(f,'junction')
            if not tag and text.startswith('</net'):
                insert(f,'edge');insert(f,'junction');insert(f,'connection')
            node=junction_of(tag,a,ends) if tag in ('junction','connection') or tag=='edge' and a.get('function') else None
            key=('road',a.get('id')) if tag=='edge' and not a.get('function') else (tag,node)
            if key in replacements:
                if key not in placed:
                    f.write(replacements[key]);placed.add(key)
            else:
                f.write(text)
    if placed!=set(replacements):
        raise ValueError('Some patch blocks could not be placed')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source');parser.add_argument('patch');parser.add_argument('out')
    args=parser.parse_args()
    apply(args.source,args.patch,args.out)
    print('VERIFIED text patch applied for REVIEW ONLY; admission checks still required')
