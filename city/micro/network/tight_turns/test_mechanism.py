"""A two-movement junction built from nothing, with explicit mutual foe bits."""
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
from evidence import save, provenance


def invented_crossing():
    root = ET.Element('net',version='1.20')
    ET.SubElement(root,'location',netOffset='0,0',convBoundary='-160,-20,175,25',
                  origBoundary='-160,-20,175,25',projParameter='!')
    def edge(name, shape, length, speed, start=None, end=None):
        attrs = dict(id=name)
        if start:
            attrs.update({'from':start,'to':end,'priority':'1'})
        else:
            attrs['function'] = 'internal'
        e = ET.SubElement(root,'edge',attrs)
        ET.SubElement(e,'lane',id=name+'_0',index='0',speed=str(speed),length=str(length),width='3.2',shape=shape)
    edge(':J_0','10,3.2 -10,3.2',20,13.89)
    edge(':J_1','0,0 0,2.5',2.5,3)
    edge(':J_2','0,2.5 0,6.4',3.9,3)
    edge('through_in','160,3.2 10,3.2',150,13.89,'east','J')
    edge('through_out','-10,3.2 -160,3.2',150,13.89,'J','west')
    edge('turn_in','-150,0 0,0',150,13.89,'southwest','J')
    edge('turn_out','0,6.4 -150,6.4',150,13.89,'J','northwest')
    j = ET.SubElement(root,'junction',id='J',type='priority',x='0',y='3.2',
                      incLanes='through_in_0 turn_in_0',intLanes=':J_0_0 :J_2_0',shape='-10,-2 10,-2 10,8 -10,8')
    ET.SubElement(j,'request',index='0',response='00',foes='10',cont='0')
    ET.SubElement(j,'request',index='1',response='01',foes='01',cont='1')
    ET.SubElement(root,'junction',id=':J_2_0',type='internal',x='0',y='2.5',
                  incLanes=':J_1_0 through_in_0',intLanes=':J_0_0')
    for name,x,y,inc in [('east',160,3.2,''),('west',-160,3.2,'through_out_0'),
                          ('southwest',-150,0,''),('northwest',-150,6.4,'turn_out_0')]:
        ET.SubElement(root,'junction',id=name,type='dead_end',x=str(x),y=str(y),incLanes=inc,intLanes='',shape=f'{x},{y}')
    def link(a,b,via=None,direction='s',state='M'):
        attrs = {'from':a,'to':b,'fromLane':'0','toLane':'0','dir':direction,'state':state}
        if via:
            attrs['via'] = via
        return ET.SubElement(root,'connection',attrs)
    through = link('through_in','through_out',':J_0_0')
    link('turn_in','turn_out',':J_1_0','l','m')
    link(':J_0','through_out')
    link(':J_1','turn_out',':J_2_0','l','m')
    link(':J_2','turn_out',direction='l')
    return root,through


def test_waiting_body_is_not_protected_by_a_foe_bit(tmp_path):
    evidence = []
    row = dict(junction='J',from_edge='turn_in',to_edge='turn_out',from_lane='0',to_lane='0')
    root,through = invented_crossing()
    assert root.find('junction').findall('request')[0].get('foes') == '10'
    work = HERE/'work'; work.mkdir(exist_ok=True)
    with open(work/'simulation.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for mode in ('base','move','before'):
            changed,status = variant(root,row,mode,through)
            structure(root,changed,row,mode)
            for control in (True,False):
                net,rou = tmp_path/'net.xml',tmp_path/'routes.xml'
                ET.ElementTree(changed).write(net)
                count = routes(rou,row,through,2,control)
                paths = {k:tmp_path/(k+'.xml') for k in ('fcd','trips','collisions')}
                memory()
                command = [SUMO,'-n',str(net),'-r',str(rou),'--seed','61001','--end','160',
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
                result.update(mode=mode,control=control,scheduled=count,variant_status=status,
                              inputs=provenance(command,net,rou),
                              status='SOFTWARE TEST; ASSUMED invented geometry',sumo_stderr=run.stderr)
                evidence.append(result)
                save('minimal_evidence.json',evidence)
                if control:
                    assert result['collision_count'] == 0 and result['finished'] == count
    unsafe = next(r for r in evidence if r['mode']=='base' and not r['control'])
    assert unsafe['collision_count'] > 0
    assert unsafe['stopped_overlap_frames'] > 0
    for mode in ('move','before'):
        result = next(r for r in evidence if r['mode']==mode and not r['control'])
        assert result['stopped_overlap_frames'] == 0
        assert result['stopped_intrusion_frames'] == 0
