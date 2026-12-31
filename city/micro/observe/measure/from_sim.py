"""Write the same CSV as tap.html, but from a recorded simulation run.  measure.py then treats both alike.

    python3 from_sim.py RUN_FOLDER --edge s_in --out sim_south.csv [--from 900 --to 4500]

RUN_FOLDER is a pilot's seed folder.  --edge is the road that ends at the stop line (w_in, e_in, s_in, n_in).
"L" and the queue count follow the definitions at the top of measure.py: cars standing at the moment of
green, in the lane or in the road behind it that leads only into that lane.
Only the lanes that obey the same light as the straight-ahead lanes are written (a lane with only its own
arrow is left out, as you would when filming one light).  No measuring is done here.
"""
import argparse
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "..", "checks"))
import runfiles                               # noqa: E402
from netfile import Net                       # noqa: E402
from overlaps import car_sizes                # noqa: E402

FRONT = 1.0             # m from the front of the car to its front wheels (ASSUMED)
SLOW = 5 / 3.6          # slower than 5 km/h = standing (ASSUMED, the pilots' own limit)
BIG = 7.0               # m; a longer vehicle is "big" (ASSUMED)
SEEN = 20               # cars; a queue count is not taken further than this (ASSUMED, same as on the page)


def colour(letter):
    return "green" if letter in "Gg" else "yellow" if letter == "y" else "red"


def own_road(net, lane):
    """The lane, and the road behind it that leads only into this lane (not past an earlier traffic light).

    Where one road splits into two lanes, the short connecting pieces still overlap, so they are not counted."""
    goes_to, comes_from = collections.defaultdict(set), collections.defaultdict(list)
    for k in net.links:
        if not k["crossing"]:
            goes_to[k["from_lane"]].add(k["to_lane"])
            comes_from[k["to_lane"]].append(k)
    own, todo = {lane}, [lane]
    while todo:
        for k in comes_from[todo.pop()]:
            behind = k["from_lane"]
            if behind not in own and len(goes_to[behind]) == 1 and not k["tl"]:
                own.update([behind, *k["chain"]])
                todo.append(behind)
    return own


def lane_paths(net):
    """Connect every lane, including the short pieces inside a junction."""
    onward = collections.defaultdict(set)
    for link in net.links:
        if not link["crossing"]:
            path = [link["from_lane"], *link["chain"], link["to_lane"]]
            for a, b in zip(path, path[1:]):
                onward[a].add(b)
    return onward


def queue_distances(net, lane, onward):
    """Metres from each feeder's start to this stop line."""
    own = own_road(net, lane)
    behind = collections.defaultdict(list)
    for a in own:
        for b in onward[a] & own:
            behind[b].append(a)
    distance = {lane: net.lanes[lane]["length"]}
    todo = [lane]
    while todo:
        b = todo.pop()
        for a in behind[b]:
            d = net.lanes[a]["length"] + distance[b]
            if d < distance.get(a, float("inf")):
                distance[a] = d
                todo.append(a)
    return distance


def travel(net, onward, start, old_pos, lane, pos, moved):
    """Follow the unique lane path possible in this step."""
    if lane == start:
        return pos - old_pos
    left = net.lanes[start]["length"] - old_pos
    # Allow for the two-decimal rounding of position, speed and lane lengths.
    if left + pos > moved + 0.05:
        raise runfiles.Missing(f"impossible crossing distance from {start} to {lane}")
    # A car can change lanes on the last step. Keep the last observed approach lane.
    if lane.startswith(":") and any(k["frm"] == start.rsplit("_", 1)[0] and k["chain"][:1] == [lane]
                                    for k in net.links):
        return left + pos
    todo = [(start, left, (start,), True)]
    paths = []
    while todo:
        here, distance, path, known = todo.pop()
        for nxt in onward[here]:
            if nxt == lane:
                if not known or abs(distance + pos - moved) <= 0.05:
                    paths.append(path)
            elif nxt not in path:
                length = net.lanes.get(nxt, {}).get("length")
                # Without a length we know only a lower bound on the path distance.
                minimum = distance if length is None else distance + length
                if minimum + pos <= moved + 0.05:
                    todo.append((nxt, minimum, path + (nxt,), known and length is not None))
    if len(paths) != 1:
        raise runfiles.Missing(f"cannot identify one crossing path from {start} to {lane}")
    return left + pos if len(paths[0]) == 1 else moved


def taps_from_run(run_dir, edge, t_from=0.0, t_to=1e9, front=FRONT):
    """(facts, taps).  front=None times a car when it is first seen inside the junction (the pilots' rule)."""
    used = runfiles.options_used(runfiles.find(run_dir, "fcd.xml"))
    net = Net(used["net-file"])
    routes = [p for p in used.get("route-files", "").split(",") if os.path.exists(p)]
    size, _ = car_sizes(run_dir, routes or [os.path.join(run_dir, "trips.rou.xml")])
    lights = sorted(runfiles.light_states(run_dir).items())

    # the light we "film": the one of the straight-ahead link
    links = [k for k in net.links if k["frm"] == edge and k["tl"]]
    if not links:
        raise runfiles.Missing(f"no light at the end of road {edge}")
    main = next((k for k in links if k["dir"] == "s"), links[0])
    tl, junction = main["tl"], net.edges[edge]["to"]
    seen = [(t, s[tl]) for t, s in lights if tl in s]
    lanes, other_lanes = {}, []
    car_lanes = sorted({k["from_lane"] for k in links}, key=lambda l: net.lanes[l]["index"])
    for number, lane_id in enumerate(car_lanes, 1):                  # lane 1 = the car lane by the kerb
        mine = [k for k in links if k["from_lane"] == lane_id]
        # a shared lane counts if ONE of its turns always shows the same colour as the filmed light
        if any(all(colour(s[k["li"]]) == colour(s[main["li"]]) for _, s in seen) for k in mine):
            lanes[lane_id] = number
        else:
            other_lanes.append(number)

    # SUMO writes a new colour against the step in which cars ALREADY move under it, so the change itself
    # is one step earlier than the label.  Without this the first car can cross "before green".
    step = float(used.get("step-length", 1))
    taps, greens, before_state = [], [], None
    others = sorted({k["li"] for k in net.links if k["tl"] == tl and k["frm"] != edge and not k["crossing"]})
    waiting_for_cross = False
    for label, state in seen:
        t = round(label - step, 9)
        if before_state is not None:
            old, new = colour(before_state[main["li"]]), colour(state[main["li"]])
            if old != new:
                taps.append(dict(t=t, event=new))
                if new == "green" and t_from <= t < t_to:
                    greens.append(t)
                if new == "red":
                    waiting_for_cross = True
            if waiting_for_cross and any(colour(state[i]) == "green" and colour(before_state[i]) != "green"
                                         for i in others):
                taps.append(dict(t=t, event="cross_green"))
                waiting_for_cross = False
        before_state = state

    taps = [x for x in taps if t_from <= x["t"] < t_to]
    onward = lane_paths(net)
    own = {number: queue_distances(net, lane, onward) for lane, number in lanes.items()}
    last_seen, pending, crossed, standing = {}, {}, [], {}
    for t, cars in runfiles.positions(run_dir):
        if t >= t_to + step:
            continue
        if t in greens:
            standing[t] = {}
            for number, distances in own.items():
                queue = sorted((distances[car[4]] - car[5], v) for v, car in cars.items()
                               if car[4] in distances and car[3] < SLOW)
                standing[t][number] = {v for _, v in queue[:SEEN]}
        for vid, (_, _, _, speed, lane, pos) in cars.items():
            old = last_seen.get(vid)
            last_seen[vid] = (t, lane, pos)
            # A bumper can enter before the cut while the wheels have yet to cross.
            if t < t_from and (front is None or pos >= front):
                pending.pop(vid, None)
                continue
            if old is None:
                continue
            old_t, old_lane, old_pos = old
            if old_lane in lanes and lane.rsplit("_", 1)[0] != edge:
                pending[vid] = (old_t, old_pos - net.lanes[old_lane]["length"], old_lane)
            if vid not in pending:
                continue
            if abs(t - old_t - step) > 1e-6:
                raise runfiles.Missing(f"gap in positions at crossing of {vid} at {t}")
            start_t, d, stop_lane = pending[vid]
            new_d = d + travel(net, onward, old_lane, old_pos, lane, pos, speed * (t - old_t))
            if front is None or new_d >= front:
                # when the front wheels were on the line, between the two recorded moments
                when = t if front is None else start_t + (t - start_t) * (front - d) / max(new_d - d, 1e-9)
                crossed.append((when, vid, lanes[stop_lane], size(vid)[0] > BIG))
                del pending[vid]
            else:
                pending[vid] = (t, new_d, stop_lane)

    # L: of the cars standing at green, the last one to cross this lane's stop line before the next green
    crossed = sorted(c for c in crossed if t_from <= c[0] < t_to)
    last = set()
    for g, next_green in zip(greens, greens[1:] + [t_to]):
        if g not in standing:
            raise runfiles.Missing(f"no position frame at green at {g}")
        for number, waiting in standing[g].items():
            taps.append(dict(t=g, event="queue", lane=number, value=len(waiting)))
            final = None
            for i, (when, vid, lane, _) in enumerate(crossed):
                if g <= when < next_green and vid in waiting:
                    waiting.remove(vid)  # only the first visit can belong to this queue
                    if lane == number:
                        final = i
            if final is not None:
                last.add(final)
    taps += [dict(t=when, event="car", lane=lane, big=big, last=i in last)
             for i, (when, vid, lane, big) in enumerate(crossed)]

    meta = dict(source="simulation", junction=junction, approach=edge,
                lanes_left_out=",".join(map(str, other_lanes)) or "none")
    return meta, sorted(taps, key=lambda x: x["t"])


def write(path, meta, taps):
    with open(path, "w", encoding="utf-8") as f:
        for key, value in meta.items():
            f.write(f"# {key}: {value}\n")
        f.write("time_s,clock,event,lane,value,big,last\n")
        for x in taps:
            f.write("%.3f,,%s,%s,%s,%s,%s\n" % (x["t"], x["event"], x.get("lane", ""), x.get("value", ""),
                                             1 if x.get("big") else "", 1 if x.get("last") else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description="CSV of taps from a recorded simulation")
    ap.add_argument("run_folder")
    ap.add_argument("--edge", required=True)
    ap.add_argument("--from", dest="t_from", type=float, default=900, help="first second (pilots: 900 = 08:00)")
    ap.add_argument("--to", dest="t_to", type=float, default=4500)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    meta, taps = taps_from_run(args.run_folder, args.edge, args.t_from, args.t_to)
    write(args.out, meta, taps)
    print(f"wrote {args.out}: {sum(x['event'] == 'car' for x in taps)} cars, "
          f"{sum(x['event'] == 'green' for x in taps)} greens; lanes with another light, left out: "
          f"{meta['lanes_left_out']}")


if __name__ == "__main__":
    main()
