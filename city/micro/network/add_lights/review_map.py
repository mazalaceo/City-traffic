"""Write one PROVISIONAL candidate on either complete base for review only."""
import argparse
import json
from pathlib import Path
from common import EVIDENCE, NET, WORK, save
from patch import apply, validate


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site',required=True)
    parser.add_argument('--kind',choices=('rule','alternative'),default='rule')
    parser.add_argument('--base',choices=('v25p','v25x'),default='v25p')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    sites={s['id']:s for s in json.loads((EVIDENCE/'sites.json').read_text())}
    if args.site not in sites:
        raise ValueError('Unknown candidate; see evidence/sites.json')
    descriptor=json.loads((EVIDENCE/(args.site+'_patch.json')).read_text())
    if not descriptor.get(args.kind,{}).get('passed'):
        raise ValueError('Programme failed its structural gate')
    if args.output.exists():
        raise ValueError('Choose a new output; source/review products are never overwritten')
    source=NET
    if args.base=='v25x':
        from base import EXPECTED
        from common import digest
        source=WORK/'v25x.net.xml.gz'
        if digest(source,True)!=EXPECTED:
            raise ValueError('v25x content hash mismatch')
    patch=descriptor[args.kind]['patch']
    validate(patch['geometry'],patch['programme']['phases'])
    proof=apply(source,args.output,[patch])
    site=sites[args.site]
    save(args.output.with_suffix('.review.json'),dict(status='PROVISIONAL REVIEW ONLY; not admitted',
         id=args.site,base=args.base,place_certainty=site['certainty'],timing='UNKNOWN',
         label='PROVISIONAL; timing UNKNOWN',proof=proof))
    print(args.site,args.kind,args.base,'PROVISIONAL REVIEW ONLY; timing UNKNOWN; byte proof PASS')


if __name__=='__main__':
    main()
