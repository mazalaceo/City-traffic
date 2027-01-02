"""VERIFIED SOFTWARE TEST accounting and existing rectangle/sweep checker."""
from collections import Counter
import gzip
import json
import math
import sys
import xml.etree.ElementTree as ET
from common import HERE, elements

sys.path.insert(0, str(HERE.parents[1] / 'checks'))
from overlaps import Finder


def schedule(path):
    out = {}
    for e in elements(path):
        if e.tag != 'vehicle':
            continue
        if e.get('id') in out:
            raise ValueError('Duplicate scheduled car')
        route = e.find('route')
        if route is None:
            raise ValueError('Missing individual route')
        out[e.get('id')] = dict(depart=float(e.get('depart')), edges=route.get('edges').split())
    return out


def trip_metrics(path, cars, end):
    records = {}
    for t in elements(path):
        if t.tag != 'tripinfo':
            continue
        name = t.get('id')
        if name in records or name not in cars:
            raise ValueError('Duplicate or unscheduled trip record')
        records[name] = dict(t.attrib)
    if set(records) != set(cars):
        raise ValueError('Missing scheduled trip records')
    counts = Counter()
    entrance = road = 0.0
    entrance_upper = road_upper = 0.0
    for name, car in cars.items():
        t = records[name]
        window = max(0, end - car['depart'])
        if float(t['depart']) < 0:
            counts['never_entered'] += 1
            entrance += window
            entrance_upper += window
            road_upper += window
            continue
        counts['entered'] += 1
        d, loss = float(t['departDelay']), float(t['timeLoss'])
        if d < 0 or loss < 0:
            raise ValueError('Negative observed delay')
        entrance += d
        road += loss
        entrance_upper += d
        if float(t['arrival']) >= 0:
            counts['finished'] += 1
            road_upper += loss
        else:
            counts['unfinished_on_road'] += 1
            road_upper += max(loss, window - d)
    n = len(cars)
    return dict(scheduled=n, **counts,
                waiting_to_enter_departDelay_s_sum=round(entrance, 3),
                delay_on_road_timeLoss_s_sum=round(road, 3),
                waiting_to_enter_mean_per_scheduled_s=round(entrance / n, 4) if n else None,
                delay_on_road_mean_per_scheduled_s=round(road / n, 4) if n else None,
                eventual_delay_upper_s=None if counts['finished'] != n else round(entrance + road, 3),
                within_horizon_entrance_upper_s=round(entrance_upper, 3),
                within_horizon_road_upper_s=round(road_upper, 3),
                censoring_note='Observed delays only; unfinished eventual delay UNKNOWN')


def overlap_metrics(path, net, cars):
    shapes = {l.get('id'): [tuple(map(float, p.split(',')[:2])) for p in l.get('shape').split()]
              for e in elements(net) if e.tag == 'edge' for l in e.findall('lane')}
    sizes, indices, last_edge = {}, {}, {}
    finder = Finder(lambda name: sizes[name], shapes, sweep=True)
    contexts, recorded, swept = {}, {}, {}
    samples = vehicles_seen = 0
    with gzip.open(path, 'rt') as stream:
        while True:
            line = stream.readline()
            if not line:
                break
            tag, time, count = line.split()
            if tag != 'T':
                raise ValueError('Trace frame missing')
            t, n = float(time), int(count)
            vehicles = {}
            for _ in range(n):
                row = stream.readline().split()
                if len(row) != 8:
                    raise ValueError('Truncated trace')
                name, x, y, angle, speed, lane, length, width = row
                if name not in cars or name in vehicles:
                    raise ValueError('Unknown or duplicate trace car')
                sizes[name] = float(length), float(width)
                vehicles[name] = float(x), float(y), float(angle), float(speed), lane
                edge = lane.rsplit('_', 1)[0]
                route = cars[name]['edges']
                if not edge.startswith(':'):
                    old = indices.get(name, 0)
                    if edge != last_edge.get(name):
                        candidates = [i for i in range(old, len(route)) if route[i] == edge]
                        if not candidates:
                            raise ValueError('Trace road absent from scheduled route')
                        indices[name] = candidates[0]
                        last_edge[name] = edge
                i = indices.get(name, 0)
                contexts[name] = route[i] + '>' + (route[i+1] if i+1 < len(route) else 'END')
            finder.step(t, vehicles)
            # Only first sightings need their current route context retained.
            for book, target in ((finder.seen, recorded), (finder.swept, swept)):
                for pair, event in book.items():
                    if pair not in target:
                        target[pair] = dict(streams=sorted(contexts[v] for v in pair), **event)
            samples += 1
            vehicles_seen += n
    observed, between = finder.pairs(), finder.between_steps()
    def compact(pairs, context):
        out = {}
        for pair, event in pairs.items():
            key = '|'.join(context[pair]['streams'])
            value = out.setdefault(key, dict(pairs=0, clips=0, maximum_depth_m=0.0,
                                             first_s=event['time'], lane=event['lane']))
            value['pairs'] += 1
            value['clips'] += event['clip']
            value['maximum_depth_m'] = round(max(value['maximum_depth_m'], event['depth']), 4)
        return out
    return dict(status='VERIFIED existing checks/overlaps.py Finder, unchanged 5 cm and sweep rules',
                samples=samples, car_samples=vehicles_seen,
                recorded=compact(observed, recorded), swept_only=compact(between, swept))


def collision_metrics(path, cars):
    events = []
    for e in elements(path):
        if e.tag != 'collision':
            continue
        events.append(dict(e.attrib))
    return events
