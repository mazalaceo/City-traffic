"""Use the installed SUMO library for the checker fixtures that drive cars."""
from ctypes import CDLL, c_char_p, c_int, POINTER
from types import SimpleNamespace
import sys
import pytest

if __name__ != '__main__':
    raise ImportError('Test driver only')

run = CDLL('.work/local.so').call
run.argtypes = [c_int, POINTER(c_char_p)]
run.restype = c_char_p


def call(*args):
    array = (c_char_p * len(args))(*(str(a).encode() for a in args))
    result = run(len(args), array).decode()
    if result.startswith('ERROR '):
        raise RuntimeError(result)
    return result


def lights(name):
    programs = []
    for i, line in enumerate(call('lights', name).splitlines()):
        parts = iter(map(float, line.split()))
        phases = [SimpleNamespace(duration=d, minDur=next(parts), maxDur=next(parts)) for d in parts]
        programs.append(SimpleNamespace(index=i, phases=phases))
    return programs


def set_lights(name, program):
    values = [v for p in program.phases for v in (p.duration, p.minDur, p.maxDur)]
    call('setLights', name, program.index, *values)


vehicle = SimpleNamespace(
    getIDList=lambda: call('ids').split(),
    getRoadID=lambda v: call('road', v),
    getLanePosition=lambda v: float(call('distance', v)),
    getPosition=lambda v: tuple(map(float, call('position', v).split())),
    moveTo=lambda *a: call('move', *a),
    setSpeed=lambda *a: call('speed', *a),
    setSpeedMode=lambda *a: call('mode', *a),
    setLaneChangeMode=lambda *a: call('laneMode', *a),
    changeLane=lambda *a: call('lane', *a))
# The existing fixtures import traci inside their driving functions.
# Route only these test calls to libsumo. Run the original tests as written.
sys.modules['traci'] = SimpleNamespace(
    vehicle=vehicle, lane=SimpleNamespace(setMaxSpeed=lambda *a: call('limit', *a)),
    trafficlight=SimpleNamespace(getAllProgramLogics=lights, setProgramLogic=set_lights),
    start=lambda cmd: call('start', *cmd),
    simulationStep=lambda: call('step'),
    close=lambda: call('close'))
raise SystemExit(pytest.main(sys.argv[1:]))
