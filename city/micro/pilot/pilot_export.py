"""Turn SUMO's output into the "ubtrace" file the viewer reads (format: ../ARCHITECTURE.md)."""
import hashlib
import json
import math
import os

import pilot_sim
from pilot_results import read_fcd, read_tls

sumolib = pilot_sim.sumolib


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def xy_list(shape):
    return [[round(p[0], 1), round(p[1], 1)] for p in shape]


def geometry(net_path, J, links):
    """Lanes, junction outlines, crossings and signal links of the network."""
    net = sumolib.net.readNet(net_path, withInternal=True)
    lanes = []
    for edge in net.getEdges():
        for lane in edge.getLanes():
            lanes.append(dict(id=lane.getID(), edge=edge.getID(), index=lane.getIndex(),
                              width=round(lane.getWidth(), 2), internal=edge.getID().startswith(":"),
                              shape=xy_list(lane.getShape())))
    junctions = [dict(id=n.getID(), shape=xy_list(n.getShape()))
                 for n in net.getNodes() if len(n.getShape()) > 2 and not n.getID().startswith(":")]
    crossings = [dict(id=c[0], width=c[3], shape=xy_list(c[2])) for c in J.CROSSINGS]
    end = {l.getID(): l.getShape()[-1] for e in net.getEdges() for l in e.getLanes()}
    out_links = [{"i": l["i"], "from": l["frm"], "to": l["to"], "dir": l["dir"],
                  "x": round(end[l["frm"]][0], 1), "y": round(end[l["frm"]][1], 1)} for l in links]
    return lanes, junctions, crossings, out_links


def vehicle_entries(fcd_path, t0, step, n_steps, lane_index, describe):
    """The "vehicles" list of the recording. describe(id) -> (type, length, width, from, to).
    Only the looks at exactly t0, t0 + step, ... are kept, so `step` may be coarser than the run's."""
    # one entry per car; if it vanishes and comes back (teleport) a second entry "id#2" starts
    entries, current, seen = [], {}, {}
    for t, veh in read_fcd(fcd_path):
        k = int(round((t - t0) / step))
        if k < 0 or k >= n_steps or abs(t - t0 - k * step) > 1e-6:
            continue
        for vid, v in veh.items():
            x, y, angle, speed, lane, sig = v
            e = current.get(vid)
            if e is None or e["start"] + len(e["x"]) != k:      # new, or there is a gap
                seen[vid] = seen.get(vid, 0) + 1
                typ, length, width, source, target = describe(vid)
                e = dict(id=vid if seen[vid] == 1 else "%s#%d" % (vid, seen[vid]), type=typ,
                         length=length, width=width, start=k,
                         x=[], y=[], a=[], v=[], l=[], s=[])
                e["from"], e["to"] = source, target
                if seen[vid] > 1:
                    e["after_teleport"] = True
                entries.append(e)
                current[vid] = e
            e["x"].append(int(round(x * 10)))
            e["y"].append(int(round(y * 10)))
            e["a"].append(int(round(angle)) % 360)
            e["v"].append(int(round(speed * 10)))
            e["l"].append(lane_index[lane])
            e["s"].append(sig)
    return entries


def export(J, net, routes, paths, links, cars, result, meta, out_path, t0, seconds):
    """Write the recording of t0 .. t0+seconds (simulation seconds)."""
    step = J.STEP
    n_steps = int(round(seconds / step))
    lanes, junctions, crossings, out_links = geometry(net, J, links)
    lane_index = {l["id"]: i for i, l in enumerate(lanes)}
    kind = {c[0]: (c[3], c[2]) for c in cars}
    sizes = {v["id"]: (float(v["length"]), float(v["width"])) for v in (J.CAR, J.BUS)}

    phases, last = [], None
    for t, state in read_tls(paths["tls"]):
        k = int(round((t - t0) / step))
        if 0 <= k < n_steps and state != last:
            phases.append([k, state])
            last = state

    def describe(vid):
        typ, move = kind[vid]
        x, y = move.split("-")
        return typ, sizes[typ][0], sizes[typ][1], J.ARM_NAME[x], J.ARM_NAME[y]

    entries = vehicle_entries(paths["fcd"], t0, step, n_steps, lane_index, describe)

    trace = {"format": "ubtrace", "version": 1,
             "meta": dict(meta, step_s=step, t0=t0, n_steps=n_steps,
                          sumo_version=pilot_sim.sumo_version(), net_sha256=sha256(net),
                          trips_sha256=sha256(routes),
                          facts=[{"text": a, "status": b, "source": c} for a, b, c in J.FACTS],
                          result={k: result[k] for k in ("scheduled", "entered", "finished",
                                                         "waiting_outside", "teleports")}
                          | {"overlaps": result["overlapping_pairs"]}),
             "lanes": lanes, "junctions": junctions, "crossings": crossings, "links": out_links,
             "phases": phases, "vehicles": entries}
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(trace, f, separators=(",", ":"), ensure_ascii=False)
    return trace
