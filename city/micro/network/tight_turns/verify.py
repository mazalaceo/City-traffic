"""Verify every laboratory's original inner drawing directly against v25p."""
import gzip
import json
import xml.etree.ElementTree as ET

from inventory import HERE, NET, ROUTES, Map, digest, passenger, points, route_uses
from laboratory import external_connections, structure


def tree(element):
    return element.tag,element.attrib,[tree(child) for child in element]


def build():
    source = Map(ET.parse(gzip.open(NET)).getroot())
    records = json.loads((HERE/'laboratories.json').read_text())
    maps = variants = 0
    for record in records:
        row = record['row']
        base = ET.parse(HERE/'maps'/record['variants']['base']['file']).getroot()
        assert tree(base.find('location')) == tree(source.root.find('location'))
        m = Map(base)
        assert [c.attrib for c in external_connections(m,row['junction'])] == [c.attrib for c in external_connections(source,row['junction'])]
        for name,edge in m.edges.items():
            original = source.edges[name]
            if name.startswith(':'):
                assert tree(edge) == tree(original)
                continue
            ignored = {'from','to','shape'}
            assert {k:v for k,v in edge.attrib.items() if k not in ignored} == {k:v for k,v in original.attrib.items() if k not in ignored}
            assert len(edge.findall('lane')) == len(original.findall('lane'))
            for lane,old in zip(edge.findall('lane'),original.findall('lane')):
                assert {k:v for k,v in lane.attrib.items() if k not in ('shape','length')} == {k:v for k,v in old.attrib.items() if k not in ('shape','length')}
                new_shape,old_shape = points(lane.get('shape')),points(old.get('shape'))
                incoming = original.get('to') == row['junction']
                assert (new_shape[-len(old_shape):] if incoming else new_shape[:len(old_shape)]) == old_shape
                assert float(lane.get('length')) >= float(old.get('length'))
        for name,node in m.junctions.items():
            if not name.startswith('boundary_'):
                assert tree(node) == tree(source.junctions[name])
        for light in base.findall('tlLogic'):
            match = next(t for t in source.root.findall('tlLogic') if t.get('id')==light.get('id') and t.get('programID')==light.get('programID'))
            assert tree(light) == tree(match)
        inner_names = {name for name in m.edges if name.startswith(':')}
        assert [c.attrib for c in m.connections if c.get('from') in inner_names] == [c.attrib for c in source.connections if c.get('from') in inner_names]
        for mode,info in record['variants'].items():
            path = HERE/'maps'/info['file']
            assert digest(path) == info['sha256']
            structure(base,ET.parse(path).getroot(),row,mode)
            variants += 1
        maps += 1
    inventory = json.loads((HERE/'inventory_summary.json').read_text())
    uses,_ = route_uses(ROUTES)
    turns = [c for c in source.connections if not c.get('from').startswith(':') and c.get('dir')=='t'
             and all(passenger(source.lanes[v]) for v in source.path(c)[0]+
                     [c.get('from')+'_'+c.get('fromLane'),c.get('to')+'_'+c.get('toLane')])]
    assert len(turns) == inventory['true_t']['lane_turns']
    assert sum(uses[(c.get('from'),c.get('to'))]>0 for c in turns) == inventory['true_t']['used_lane_turns']
    assert sum(uses[p] for p in {(c.get('from'),c.get('to')) for c in turns}) == inventory['true_t_edge_pair_uses']
    proof = dict(status='VERIFIED direct source comparison; SOFTWARE TEST infrastructure',
                 original_inner_crossings_match=maps,variant_structural_gates_pass=variants,
                 true_t_full_path_passenger_permissions_checked=len(turns),
                 net_sha256=digest(NET),routes_sha256=digest(ROUTES),
                 source_net_unchanged=digest(NET)==inventory['net_sha256'],
                 source_routes_unchanged=digest(ROUTES)==inventory['routes_sha256'])
    assert proof['source_net_unchanged'] and proof['source_routes_unchanged']
    (HERE/'proof.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps(proof,indent=2))


if __name__ == '__main__':
    build()
