"""Do lifts (teleports) happen at junctions touching a very short road piece more often than at others, per passing car?
Diagnosis only. DATA=FOLDER python3 short_exposure.py RUNS   (RUNS = folder with control_s42, map_s42, v25p_s42, ...)"""
import os, re, sys
from collections import Counter
from pathlib import Path
from routes import elements, OLD, NEW
import xml.etree.ElementTree as ET

def cars(p):
    return {v.get('id'): (v.get('depart'), v.find('route').get('edges').split()) for v in ET.parse(p).getroot() if v.tag == 'vehicle' and v.find('route') is not None}

L60 = Path(sys.argv[1])
BIG = ('trunk', 'primary', 'secondary', 'tertiary')

def scan(p):
    E = {}
    for el in elements(p):
        if el.tag == 'edge' and el.get('from'):
            E[el.get('id')] = (el.get('from'), el.get('to'), float(el[0].get('length')), el.get('type') or '')
    return E

def report(name, E, routes, log):
    big = lambda e: any(b in E[e][3] for b in BIG)
    pas = Counter(); shortest = {}
    for _, rt in cars(routes).values():
        for e in rt:
            if e not in E: continue
            pas[E[e][1]] += 1
            for j in E[e][:2]:
                shortest[j] = min(shortest.get(j, 1e9), E[e][2])
    main = {E[e][i] for e in E if big(e) for i in (0, 1)}
    lifts = Counter(); odd = 0
    for lane in re.findall(r"Teleporting vehicle '[^']+'.*?lane='([^']+)'", open(log).read()):
        if lane.startswith(':'): j = lane[1:].rsplit('_', 2)[0]
        else: j = E.get(lane.rsplit('_', 1)[0], (None, None))[1]
        if j in pas: lifts[j] += 1
        else: odd += 1
    print(name, 'lifts', sum(lifts.values()), 'not placed', odd)
    print('   cars', len(cars(routes)), 'top lift junctions', [(j, n, round(shortest[j],1), pas[j]) for j, n in lifts.most_common(14)])
    for where, ok in (('junctions touching a main road', lambda j: j in main), ('all junctions', lambda j: True)):
        for lab, lo, hi in (('piece < 1 m', 0, 1), ('1-5 m', 1, 5), ('5-15 m', 5, 15), ('none < 15 m', 15, 1e10)):
            js = [j for j in pas if ok(j) and lo <= shortest[j] < hi]
            p = sum(pas[j] for j in js); l = sum(lifts[j] for j in js)
            busy = [j for j in js if pas[j] >= 500]
            print(f'   {where:32} {lab:12} junctions {len(js):6} busy {len(busy):4} passages {p:8} lifts {l:4} per 100,000 passages {1e5*l/max(p,1):6.1f}  junctions with a lift {sum(lifts[j]>0 for j in js)}')

SETS = [('old map', OLD, 'control', 'routes.rou.xml'), ('new map, old trips', NEW, 'map', 'routes.rou.xml'),
        ('new map, building trips', NEW, 'v25p', 'sample.rou.xml')]
for name, net, case, file in SETS:
    E = scan(net)
    for r in (f'{case}_s42', f'{case}_s7'):
        report(f'{name} {r}', E, L60 / r / file, L60 / r / 'sumo.log')
