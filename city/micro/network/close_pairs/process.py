"""Serial bounded processes and atomic, fingerprinted records."""
import collections
import json
import os
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from model import BIN, HERE, digest, save
from pyproj import datadir


def execute(command, folder, timeout=1200):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        memory = subprocess.check_output(['free','-m'],text=True)
        if int(memory.splitlines()[1].split()[-1]) >= 4000:
            break
        print('Waiting for 4000 MB available',flush=True)
        time.sleep(30)
    command = [os.path.relpath(x,folder) if isinstance(x,Path) else str(x) for x in command]
    save(folder/'command.json',command)
    (folder/'memory.txt').write_text(memory)
    started = time.monotonic()
    with (folder/'console.txt').open('w') as f:
        result = subprocess.run(command,cwd=folder,stdout=f,stderr=subprocess.STDOUT,
                                timeout=timeout,env=dict(os.environ,OMP_NUM_THREADS='1',
                                OPENBLAS_NUM_THREADS='1',NUMBA_NUM_THREADS='1',SUMO_HOME=str(BIN.parent),
                                PROJ_DATA=datadir.get_data_dir()))
    return dict(returncode=result.returncode,wall_s=round(time.monotonic()-started,3))


def warnings(folder):
    text = (Path(folder)/'console.txt').read_text()
    # Keep complete messages: a changed count of any warning is a new warning.
    return collections.Counter(s.strip() for s in text.splitlines() if 'Warning:' in s or 'Error:' in s)


def simulate(net, routes, folder, seed, end):
    folder = Path(folder).resolve()
    result = execute([BIN/'sumo','--net-file',Path(net).resolve(),'--route-files',Path(routes).resolve(),
                      '--seed',seed,'--end',end,'--threads','1','--time-to-teleport','-1',
                      '--collision.action','warn','--collision.check-junctions','true',
                      '--tripinfo-output','tripinfo.xml','--tripinfo-output.write-unfinished','true',
                      '--tripinfo-output.write-undeparted','true','--collision-output','collisions.xml',
                      '--no-step-log','true','--duration-log.disable','true'],folder)
    result['warnings'] = dict(warnings(folder))
    if result['returncode']:
        result['error'] = (folder/'console.txt').read_text()[-2000:]
        return result
    records = []
    for _, e in ET.iterparse(folder/'tripinfo.xml'):
        if e.tag == 'tripinfo':
            records.append({k:e.get(k) for k in ('id','depart','arrival','departDelay','timeLoss',
                                                'departLane','arrivalLane','departPos','arrivalPos')})
            e.clear()
    collisions = [dict(e.attrib) for e in ET.parse(folder/'collisions.xml').getroot() if e.tag == 'collision']
    result.update(records=records,collisions=collisions)
    return result
