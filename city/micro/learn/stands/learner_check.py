"""Check that the API preserves every ordinary learner input value."""
import argparse
import itertools
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from counter import HERE, digest, lifts, save
from runner import run_sumo
from validate import xml_input


def records(path):
    with xml_input(path) as stream:
        for _,item in ET.iterparse(stream):
            row = item.tag,dict(item.attrib)
            item.clear()
            yield row


def equal_xml(left,right):
    for number,(a,b) in enumerate(itertools.zip_longest(records(left),records(right))):
        if a != b:
            raise AssertionError(f'{Path(right).name} record {number} differs: {a} / {b}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data',type=Path,default=Path('../../data'))
    parser.add_argument('--output',type=Path,default=HERE.relative_to(Path.cwd())/'evidence_learner')
    args = parser.parse_args()
    source = args.data/'learned/D_s42/day_016'
    with (source/'tripinfo.xml').open() as stream:
        header = stream.read(5000)
    def value(key):
        return re.search(rf'<{key} value="([^"]+)"',header)[1]
    seconds = run_sumo(args.data/'v25p/working.net.xml.gz',source/'routes.rou.xml',args.output,
                       float(value('begin')),float(value('end')),300,int(value('seed')),
                       float(value('time-to-teleport')))
    for name in ('tripinfo.xml','vehroute.xml','edges.xml'):
        equal_xml(source/name,args.output/name)
        print(name,'every XML data attribute identical',flush=True)
    if lifts(source/'sumo.log') != lifts(args.output/'sumo.log'):
        raise AssertionError('source lift events differ')
    result = json.loads((args.output/'result.json').read_text())
    validation = dict(status='VERIFIED SOFTWARE TEST',passed=True,method='libsumo',
                      seconds=seconds,cars=result['scheduled'],stand300=result['stand300'],
                      lifts=result['lifts'],ordinary_learner_data_identical=True,
                      source_hashes={name:digest(source/name) for name in
                                     ('tripinfo.xml','vehroute.xml','edges.xml','sumo.log')},
                      checker_sha256=digest(Path(__file__)))
    save(args.output/'validation.json',validation)
    print(json.dumps(validation,sort_keys=True),flush=True)


if __name__ == '__main__':
    main()
