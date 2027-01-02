"""Validate every map and demand against installed schemas without network access."""
import json
import xml.etree.ElementTree as ET

from lxml import etree

from inventory import HERE, digest
from laboratory import variant
from run_tests import routes
from test_mechanism import invented_crossing
from test_narrow_paths import narrow_crossing

SCHEMAS = '/usr/local/lib/python3.13/site-packages/sumo/data/xsd/'


def build():
    parser = etree.XMLParser(no_network=True)
    net_schema = etree.XMLSchema(etree.parse(SCHEMAS+'net_file.xsd',parser))
    route_schema = etree.XMLSchema(etree.parse(SCHEMAS+'routes_file.xsd',parser))
    records = json.loads((HERE/'laboratories.json').read_text())
    proof = dict(status='VERIFIED offline XML schema validation; SOFTWARE TEST inputs',maps={},routes={},fixtures=0)
    for r in records:
        for mode,info in r['variants'].items():
            path = HERE/'maps'/info['file']
            net_schema.assertValid(etree.parse(str(path),parser))
            proof['maps'][path.name] = digest(path)
        for gap in (2,4,8):
            for control in (True,False):
                path = HERE/'work/schema_routes.xml'
                routes(path,r['row'],r['through'],gap,control)
                route_schema.assertValid(etree.parse(str(path),parser))
                proof['routes'][f'{r["case"]}_{gap}_{control}'] = digest(path)
    row = dict(junction='J',from_edge='turn_in',to_edge='turn_out',from_lane='0',to_lane='0')
    for make in (invented_crossing,narrow_crossing):
        root,through = make()
        for mode in ('base','move','before'):
            changed,_ = variant(root,row,mode,through)
            net_schema.assertValid(etree.fromstring(ET.tostring(changed)))
            proof['fixtures'] += 1
    (HERE/'schema_proof.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(f'VERIFIED local schemas: {len(proof["maps"])} maps, {len(proof["routes"])} demand files, {proof["fixtures"]} fixture maps')


if __name__ == '__main__':
    build()
