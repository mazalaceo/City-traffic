"""Write the corridor's recording (the "ubtrace" format of ../../ARCHITECTURE.md, unchanged).

The format has one string of light colours per moment. With two lights we glue them: junction 1's
letters first, then junction 2's, and the link numbers of junction 2 are shifted to match.
"""
import json
import os
import xml.etree.ElementTree as ET

import build
import corridor as C
import pilot_export       # shared: map shapes and the list of cars
import pilot_sim

TRACE_STEP = 1.0          # seconds between recorded moments (coarser than the pilots, to keep the file small)

FACTS = [
    ("NOT VERIFIED: nothing here is checked against the street", "ASSUMED",
     "no counts, timings or lane arrows are known for these junctions"),
    ("Junction 1 (Eh nyalhas) has a light", "VERIFIED", "JICA 2022 table 3.16; TCC report 2023, p.4-5"),
    ("Junction 2 is the light TCC calls Tasgany ovoo", "ASSUMED",
     "TCC 2022 p.54 names a light there; the match to this map junction is our inference"),
    ("Bayanburd had a signal programme in 2023", "VERIFIED", "TCC 2023 p.5, high reliability"),
    ("No roundabout lights in this model. Ring cars have priority", "ASSUMED", "controlled arms unknown"),
    ("Junction 1 avenue arrows preceded straight green in 2023", "VERIFIED",
     "TCC 2023 p.34, high reliability for 2023. Current order unknown"),
    ("Current phases, lengths and offset", "ASSUMED", "rules in the README"),
    ("Roads and lane counts", "MAPPED", "OpenStreetMap, as converted for the city map"),
    ("Turn lanes (one left-only lane where there is a left arrow)", "ASSUMED", "no arrows are mapped"),
    ("Cars and their routes", "ASSUMED", "MODEL ESTIMATE: the city model's trips, cut to the corridor"),
    ("When each car arrives at the corridor", "ASSUMED", "MODEL ESTIMATE from the city model's travel times"),
    ("Driver behaviour and vehicle size", "ASSUMED", "SUMO default values, car 4.8 m x 1.8 m"),
    ("13 local side streets that meet the avenue are left out; no pedestrians, no buses", "ASSUMED",
     "known omissions"),
]


def place_name(net, road, inside):
    name = net.getEdge(road).getName()
    return (name or "slip road") + (" (inside)" if inside else "")


def read_lights(tls_path):
    """{second: {light: letters}} from SUMO's record of the lights."""
    now = {}
    for el in ET.parse(tls_path).getroot().findall("tlsState"):
        now.setdefault(float(el.get("time")), {})[el.get("id")] = el.get("state")
    return now


def light_phases(now, t0, n_steps):
    """[[step, letters of J1 + letters of J2], ...], one row each time something changes."""
    out, last = [], None
    for k in range(n_steps):
        states = now[t0 + k * TRACE_STEP]
        state = "".join(states[light] for light in C.LIGHTS)
        if state != last:
            out.append([k, state])
            last = state
    return out


def export(net_path, routes, paths, cars, result, seed, times, cycle, t0, out_path, warnings=(), share=1.0, l2=False,
           seconds=C.TRACE_SECONDS):
    """warnings = extra sentences about THIS run, shown with the facts."""
    lights = read_lights(paths["tls"])                  # the run may end before the full length
    n_steps = min(int(round(seconds / TRACE_STEP)), int((max(lights) - t0) / TRACE_STEP) + 1)
    links, shift = [], 0
    for light, (node, mine) in build.signal_links(net_path).items():
        links += [dict(l, i=l["i"] + shift) for l in mine]
        shift += 1 + max(l["i"] for l in mine)
    lanes, junctions, crossings, out_links = pilot_export.geometry(net_path, C, links)
    lane_index = {l["id"]: i for i, l in enumerate(lanes)}
    net = pilot_sim.sumolib.net.readNet(net_path)
    mine = {c["id"]: c for c in cars}
    size = float(C.CAR["length"]), float(C.CAR["width"])

    def describe(vid):
        c = mine[vid]
        return ("car", size[0], size[1], place_name(net, c["roads"][0], c["starts_here"]),
                place_name(net, c["roads"][-1], c["ends_here"]))

    entries = pilot_export.vehicle_entries(paths["fcd"], t0, TRACE_STEP, n_steps, lane_index, describe)
    meta = dict(
        title=title(share, l2), place=C.NAME,
        lat=C.LAT, lon=C.LON, scenario="cycle %s, %s arrival times" % (cycle, times), seed=seed,
        step_s=TRACE_STEP, t0=t0, n_steps=n_steps, clock_start=clock(t0),
        sumo_version=pilot_sim.sumo_version(), net_sha256=pilot_export.sha256(net_path),
        trips_sha256=pilot_export.sha256(routes),
        facts=[{"text": a, "status": b, "source": c} for a, b, c in share_fact(share) + plan_fact(l2) + list(warnings) + FACTS],
        result={k: result[k] for k in ("scheduled", "entered", "finished", "waiting_outside",
                                       "teleports", "overlaps")})
    trace = {"format": "ubtrace", "version": 1, "meta": meta, "lanes": lanes, "junctions": junctions,
             "crossings": crossings, "links": out_links, "phases": light_phases(lights, t0, n_steps),
             "vehicles": entries}
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(trace, f, separators=(",", ":"), ensure_ascii=False)
    return trace


def share_fact(share):
    """The first sentence of a recording made with only part of the cars."""
    if share >= 1:
        return []
    return [("Only %d %% of the corridor cars: a SOFTWARE TEST of the map, not traffic results. The scenario is "
             "all the cars" % round(100 * share), "ASSUMED", "load step")]


def plan_fact(l2):
    """Said when the run used the second light plan."""
    if not l2:
        return []
    return [("Light plan L2, a MAP TEST: green is shared by our own model's flows. It is not the real plan "
             "and not a proposal", "ASSUMED", "variant L2")]


def title(share, l2=False):
    text = "Unverified corridor: Bayanburd - L.Enebish avenue - Eh nyalhas"
    if l2:
        text = "light plan L2 (map test) - " + text
    if share < 1:
        text = "%d %% of the cars, software test - %s" % (round(100 * share), text)
    return text


def clock(second):
    """The clock at simulation second `second`, e.g. "08:45"."""
    h, m = map(int, C.CLOCK_START.split(":"))
    total = h * 60 + m + int(second) // 60
    return "%02d:%02d" % (total // 60, total % 60)
