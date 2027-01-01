"""Recreate rejected city review maps from small patches, without a rebuild."""

import argparse
import json
from pathlib import Path
from common import HERE, checksum, dump
from drawing import materialize, require


def restore(source, patch_file, target):
    patch=json.loads(patch_file.read_text())
    require(checksum(source)==patch['source_map_sha256'],'Source fingerprint differs; refuse patch')
    replacements={tuple(row['key']):row['text'] for row in patch['replacements']}
    target.parent.mkdir(parents=True,exist_ok=True)
    return materialize(source,target,replacements,patch['additions'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--out',type=Path,default=HERE/'.work/review_maps')
    args=parser.parse_args()
    proofs={}
    for patch in sorted((HERE/'evidence').glob('*_patch.json')):
        name=patch.stem.removesuffix('_patch')
        target=args.out/(name+'.rejected.net.xml.gz')
        proofs[name]=restore(args.data/'v25p/working.net.xml.gz',patch,target)
        print('VERIFIED restored rejected map',name,'outside bytes identical',proofs[name]['outside_bytes_identical'],flush=True)
    dump(HERE/'evidence/restore.json',proofs)


if __name__=='__main__':
    main()
