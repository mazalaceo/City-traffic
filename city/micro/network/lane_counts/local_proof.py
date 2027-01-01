"""Independent outside-byte proof for complete candidate-area transplants."""
import copy
import gzip
import json
import xml.etree.ElementTree as ET
from common import HERE,save,digest
from local_redraw import WORK,SOURCE
from local_checks import splice,outside_digest
from old_method import flare


def main():
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:base=json.load(f)
    for case in ('two','flare'):
        checked=json.loads((HERE/f'evidence/local_{case}_checks.json').read_text())
        if not checked['admitted'] or checked['candidate_sha256']!=digest(WORK/f'{case}.net.xml'):raise RuntimeError('Static gate failed or stale')
        area=copy.deepcopy(base)
        if case=='flare':area['core'].append(flare.NODE);area['extra_roads']=[flare.TAIL]
        root=ET.parse(WORK/f'{case}.net.xml').getroot();out=WORK/f'{case}.full.net.xml.gz'
        proof=splice(area,root,SOURCE,out);a=outside_digest(SOURCE,area);b=outside_digest(out,area)
        proof.update(independent_source=a,independent_output=b,admitted=a['sha256']==b['sha256'] and a['bytes']==b['bytes'],candidate_sha256=digest(WORK/f'{case}.net.xml'))
        save(HERE/f'evidence/local_{case}_bytes.json',proof)
        print(case,'byte proof',proof['admitted'],flush=True)
        if not proof['admitted']:raise RuntimeError('Byte proof failed')


if __name__=='__main__':main()
