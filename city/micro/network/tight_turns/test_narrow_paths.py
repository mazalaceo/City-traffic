"""Two hand-written movements retain the tight path and close outgoing roads."""
import fcntl
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from inventory import HERE, Map
from laboratory import structure, variant
from run_tests import SUMO, memory, metrics, routes
from test_mechanism import invented_crossing
from evidence import save, provenance


def narrow_crossing():
    root,through = invented_crossing()
    geometry = {
        ':J_0': ('24.27,0.48 0.63,3.15',23.79,16.67),
        ':J_1': ('0,0 0.33,1.64',1.68,3.67),
        ':J_2': ('0.33,1.64 0.92,4.62',3.03,3.67),
        'through_in': ('173.32,-16.35 24.27,0.48',150,16.67),
        'through_out': ('0.63,3.15 -148.42,19.98',150,16.67),
        'turn_in': ('-149.05,16.84 0,0',150,16.67),
        'turn_out': ('0.92,4.62 -147.76,24.43',150,4.17),
    }
    for edge in root.findall('edge'):
        shape,length,speed = geometry[edge.get('id')]
        lane = edge.find('lane')
        lane.set('shape',shape); lane.set('length',str(length)); lane.set('speed',str(speed))
    for node in root.findall('junction'):
        if node.get('id') == ':J_2_0':
            node.set('x','0.33'); node.set('y','1.64')
    return root,through


def test_waiting_repairs_do_not_fix_the_moving_body(tmp_path):
    root,through = narrow_crossing()
    row = dict(junction='J',from_edge='turn_in',to_edge='turn_out',from_lane='0',to_lane='0')
    evidence = []
    with open(HERE/'work/simulation.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for mode in ('base','move','before'):
            changed,status = variant(root,row,mode,through)
            structure(root,changed,row,mode)
            for gap in (2,4,8):
                for control in (True,False):
                    net,rou = tmp_path/'net.xml',tmp_path/'routes.xml'
                    ET.ElementTree(changed).write(net)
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
                    result = metrics(**paths,m=Map(changed),row=row,through=through.attrib)
                    result.update(mode=mode,gap_s=gap,control=control,scheduled=count,variant_status=status,
                                  inputs=provenance(command,net,rou),
                                  status='SOFTWARE TEST; ASSUMED two-path fixture',sumo_stderr=run.stderr)
                    evidence.append(result)
                    save('narrow_evidence.json',evidence)
                    if control:
                        assert result['collision_count']==0 and result['finished']==count
    # The foe bits are present in this two-movement fixture.
    assert root.find('junction').findall('request')[0].get('foes') == '10'
    for mode in ('base','move','before'):
        turning = [r for r in evidence if r['mode']==mode and not r['control']]
        assert any(r['overlap_frames'] > 0 for r in turning)
        assert any(r['collision_count'] > 0 for r in turning)
