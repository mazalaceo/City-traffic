"""The selected native counter, with the learner's eight morning inputs."""
from pathlib import Path
import json

if __package__:
    from .counter import HERE, digest, execute, save, sumo_command
else:
    from counter import HERE, digest, execute, save, sumo_command
from simulate import sumo_binary


def run_sumo(net, route_file, day_dir, begin, end, slice_s, seed, teleport_s):
    """Return elapsed seconds; reuse only a fully saved, unchanged morning."""
    folder = Path(day_dir)
    folder.mkdir(parents=True,exist_ok=True)
    inputs = dict(net=digest(net),routes=digest(route_file),begin=begin,end=end,
                  slice_s=slice_s,seed=seed,teleport_s=teleport_s,method='libsumo',
                  probe=digest(HERE/'probe.cpp'),binary=digest(HERE/'stand_probe'),
                  sumo=digest(sumo_binary()),counter=digest(HERE/'counter.py'),
                  runner=digest(Path(__file__)),command_builder=digest(HERE.parent/'simulate.py'))
    sidecar,complete = folder/'api_inputs.json',folder/'api_done.json'
    if sidecar.exists():
        if json.loads(sidecar.read_text()) != inputs:
            raise ValueError('morning inputs changed; use a fresh output folder')
    elif (folder/'result.json').exists() or complete.exists():
        raise ValueError('existing result has no API input fingerprint')
    else:
        save(sidecar,inputs)
    if complete.exists():
        saved = json.loads(complete.read_text())
        for name,expected in saved['outputs'].items():
            if digest(folder/name) != expected:
                raise ValueError('completed morning output changed')
        return saved['seconds']
    # A partial API attempt repeats only this morning, with the same inputs.
    if (folder/'result.json').exists():
        (folder/'result.json').unlink()
    command = sumo_command(net,route_file,folder,begin,end,slice_s,seed,teleport_s)
    result = execute(command,folder,begin,end,method='libsumo')
    command_file = folder/'command.json'
    values = json.loads(command_file.read_text())
    prefix = str(Path.cwd())+'/'
    save(command_file,[value[len(prefix):] if value.startswith(prefix) else value for value in values])
    names = ('tripinfo.xml','vehroute.xml','edges.xml','measure.add.xml','stands.jsonl',
             'outside.json','sumo.log','console.txt','command.json','result.json','memory_before.txt')
    save(complete,dict(status='VERIFIED SOFTWARE TEST',inputs=inputs,seconds=result['seconds'],
                       outputs={name:digest(folder/name) for name in names}))
    return result['seconds']
