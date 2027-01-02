"""Keep centreline geometry but move its internal/external bookkeeping boundary."""
import copy
import fcntl
import json
import math
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely.geometry import LineString

sys.path.insert(0,str(Path(__file__).resolve().parent))
from inventory import HERE, Map, points
from laboratory import shape_text, variant
from run_tests import SUMO, memory, metrics, routes
from test_narrow_paths import narrow_crossing
from evidence import save, provenance


def test_internal_boundary_hypothesis(tmp_path):
    root,through = narrow_crossing()
    row = dict(junction='J',from_edge='turn_in',to_edge='turn_out',from_lane='0',to_lane='0')
    root,_ = variant(root,row,'before',through)
    extended = copy.deepcopy(root)
    m = Map(extended)
    inside,outside = m.lanes[':J_0_0'],m.lanes['through_out_0']
    line = LineString(points(outside.get('shape')))
    q = line.interpolate(10)
    cut = (q.x,q.y)
    inside.set('shape',shape_text(points(inside.get('shape'))+[cut]))
    inside.set('length',str(float(inside.get('length'))+10))
    outside.set('shape',shape_text([cut]+points(outside.get('shape'))[1:]))
    outside.set('length',str(float(outside.get('length'))-10))
    original = Map(root)
    old_line = LineString(points(original.lanes[':J_0_0'].get('shape'))+points(original.lanes['through_out_0'].get('shape')))
    new_line = LineString(points(inside.get('shape'))+points(outside.get('shape')))
    assert old_line.hausdorff_distance(new_line) < 1e-6
    assert math.isclose(float(inside.get('length'))+float(outside.get('length')),173.79)
    assert [r.attrib for r in root.find('junction').findall('request')] == [r.attrib for r in extended.find('junction').findall('request')]
    from lxml import etree
    schema = etree.XMLSchema(etree.parse('/usr/local/lib/python3.13/site-packages/sumo/data/xsd/net_file.xsd',
                                        etree.XMLParser(no_network=True)))
    for fixture in (root,extended):
        schema.assertValid(etree.fromstring(ET.tostring(fixture)))
    evidence = []
    with open(HERE/'work/simulation.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for name,net_root in [('original',root),('extended_internal',extended)]:
            for gap in (2,4,8):
                for control in (True,False):
                    net,rou = tmp_path/'net.xml',tmp_path/'routes.xml'
                    ET.ElementTree(net_root).write(net)
                    count = routes(rou,row,through,gap,control)
                    paths = {k:tmp_path/(k+'.xml') for k in ('fcd','trips','collisions')}
                    memory()
                    command = [SUMO,'-n',str(net),'-r',str(rou),'--seed','61001','--end','180',
                               '--step-length','0.2','--threads','1','--time-to-teleport','-1',
                               '--collision.action','warn','--collision.check-junctions','true',
                               '--fcd-output',str(paths['fcd']),'--tripinfo-output',str(paths['trips']),
                               '--tripinfo-output.write-unfinished','true','--tripinfo-output.write-undeparted','true',
                               '--collision-output',str(paths['collisions']),'--no-step-log','true',
                               '--duration-log.disable','true','--xml-validation','local',
                               '--xml-validation.net','local','--xml-validation.routes','local']
                    run = subprocess.run(command,capture_output=True,text=True,timeout=30)
                    assert run.returncode == 0,run.stderr
                    result = metrics(**paths,m=Map(net_root),row=row,through=through.attrib)
                    result.update(mode=name,gap_s=gap,control=control,scheduled=count,
                                  inputs=provenance(command,net,rou),
                                  status='SOFTWARE TEST; ASSUMED diagnostic bookkeeping change, not a repair')
                    evidence.append(result)
                    save('boundary_evidence.json',evidence)
                    assert result['finished'] == count
                    if control:
                        assert result['collision_count'] == 0
