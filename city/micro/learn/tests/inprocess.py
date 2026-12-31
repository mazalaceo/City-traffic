"""Run pytest with real libsumo calls in place of TraCI sockets on the tiny maps."""
import ctypes
import sys
from pathlib import Path

import pytest
import traci


def install_bridge(library):
    command = ctypes.CDLL(str(library.resolve())).call_sumo
    text = ctypes.c_char_p
    command.argtypes = (text, ctypes.c_int, ctypes.POINTER(text))
    command.restype = text

    def call(name, *args):
        values = (text * len(args))(*(str(v).encode() for v in args))
        reply = command(name.encode(), len(args), values).decode()
        if reply.startswith("ERROR "):
            raise traci.exceptions.TraCIException(reply)
        return reply

    def results():
        speeds = {}
        for line in call("results").splitlines():
            edge, code, value = line.split()
            speeds.setdefault(edge, {})[int(code)] = float(value)
        return speeds

    traci.start = lambda cmd, stdout: call("start", *cmd)
    traci.close = lambda: call("close")
    traci.simulationStep = lambda t: call("step", t)
    traci.edge.subscribe = lambda edge, codes: call("subscribe", edge, *codes)
    traci.edge.getAllSubscriptionResults = results
    traci.vehicle.getIDList = lambda: call("ids").split()
    traci.vehicle.getRoadID = lambda v: call("road", v)
    traci.vehicle.getRouteIndex = lambda v: int(call("index", v))
    traci.vehicle.getLanePosition = lambda v: float(call("position", v))
    traci.vehicle.getRoute = lambda v: call("route", v).split()
    traci.vehicle.setRoute = lambda v, route: call("set", v, *route)


if __name__ == "__main__":
    install_bridge(Path(sys.argv[1]))
    sys.exit(pytest.main(sys.argv[2:]))
