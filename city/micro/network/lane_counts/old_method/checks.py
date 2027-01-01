"""Structural admission checks and a no-traffic SUMO load check."""
import flare
import priority
import merges as merge_rules
import collections
import csv
import json
import math
import subprocess
import xml.etree.ElementTree as ET
from common import BIN, HERE, digest, points, run, save
from patch import edges, movements, normalized_moves, plain

WORK = HERE/'work'


def memory():
    text = subprocess.check_output(['free','-m'],text=True)
    available = int(next(l for l in text.splitlines() if l.startswith('Mem:')).split()[-1])
    if available < 4000:
        raise RuntimeError(f'Available memory {available} MB below 4000 MB; resume later')
    return text


def warning_lines(text):
    return collections.Counter(l for l in text.splitlines() if 'Warning:' in l or 'Error:' in l or 'Cannot find proj.db' in l)


def structure(root):
    road = edges(root)
    lanes = {l.get('id'):l for e in root.findall('edge') for l in e.findall('lane')}
    links = root.findall('connection')
    errors = []
    all_edges = {e.get('id'):e for e in root.findall('edge')}
    plans = {t.get('id'):t for t in root.findall('tlLogic')}
    counts = collections.Counter()
    for c in links:
        for field,index in [('from','fromLane'),('to','toLane')]:
            lane = c.get(field)+'_'+c.get(index)
            if lane not in lanes:
                errors.append('missing lane '+lane)
        if c.get('via') and c.get('via') not in lanes:
            errors.append('missing via '+c.get('via'))
        if not c.get('from').startswith(':'):
            if c.get('from') in road:
                counts[road[c.get('from')].get('to')] += 1
        if c.get('tl'):
            n = int(c.get('linkIndex'))
            if n < 0 or c.get('tl') not in plans or any(n >= len(p.get('state')) for p in plans[c.get('tl')].findall('phase')):
                errors.append('invalid light index '+str(c.attrib))
    for j in root.findall('junction'):
        for lane in (j.get('incLanes','')+' '+j.get('intLanes','')).split():
            if lane not in lanes:
                errors.append('junction missing lane '+lane)
        req = j.findall('request')
        if not j.get('id','').startswith(':') and counts[j.get('id')] and not req:
            errors.append('missing right-of-way table '+j.get('id'))
        if req:
            if [int(r.get('index')) for r in req] != list(range(len(req))) or len(req) != counts[j.get('id')]:
                errors.append('right-of-way count '+j.get('id'))
            for r in req:
                if any(len(r.get(k,'')) != len(req) for k in ('foes','response')):
                    errors.append('right-of-way bit width '+j.get('id'))
    return errors


def geometry_gaps(root, tolerance=.1):
    """ASSUMED 0.1 m rounding tolerance; actual endpoints must meet."""
    lanes = {l.get('id'):l for e in root.findall('edge') for l in e.findall('lane')}
    gaps = []
    for c in root.findall('connection'):
        source = c.get('from')+'_'+c.get('fromLane')
        target = c.get('via') or c.get('to')+'_'+c.get('toLane')
        if source not in lanes or target not in lanes:
            continue
        gap = math.dist(points(lanes[source].get('shape'))[-1], points(lanes[target].get('shape'))[0])
        if gap > tolerance:
            gaps.append(dict(source=source,target=target,gap_m=round(gap,5)))
    return gaps


def free_times(root):
    lanes = {l.get('id'):l for e in root.findall('edge') for l in e.findall('lane')}
    onward = {(c.get('from')+'_'+c.get('fromLane'),c.get('to'),c.get('toLane')):c
              for c in root.findall('connection') if c.get('from').startswith(':')}
    out = collections.defaultdict(list)
    for c in root.findall('connection'):
        if c.get('from').startswith(':'):
            continue
        via, used, seconds, speeds = c.get('via'), set(), 0, []
        while via:
            assert via not in used, via
            used.add(via)
            l = lanes[via]
            speed = float(l.get('speed'))
            seconds += float(l.get('length')) / speed
            speeds.append(speed)
            via = onward[via,c.get('to'),c.get('toLane')].get('via')
        out[c.get('from'),c.get('to')].append((seconds,tuple(speeds)))
    return out


def check(case, load=True):
    original = ET.parse(WORK/'before.net.xml').getroot()
    new = ET.parse(WORK/f'{case}.net.xml').getroot()
    info = json.loads((HERE/f'evidence/{case}_patch.json').read_text())
    target = set(info['target_edges'])
    a,b = edges(original),edges(new)
    errors = structure(new)
    mapping=json.loads((HERE/f'evidence/{case}_path_mapping.json').read_text())
    yielding=priority.compare(original,new,mapping)
    save(HERE/f'evidence/{case}_yielding.json',yielding)
    declared={frozenset((tuple(a),tuple(b))) for a,b in merge_rules.PAIRS}
    unexpected=[d for d in yielding['differences'] if frozenset((tuple(d['link']),tuple(d['other']))) not in declared]
    if unexpected:errors.append('Undeclared yielding relationships changed')
    merges=priority.new_uncontrolled_merges(original,new,mapping)
    save(HERE/f'evidence/{case}_new_merges.json',merges)
    unfixed=[]
    idx=priority.indexed(new)
    for m in merges:
        link_a,link_b=tuple(m['link']),tuple(m['other']);ja,ia=idx[link_a];jb,ib=idx[link_b]
        if ja.findall('request')[ia].get('response')[-1-ib]=='0' and jb.findall('request')[ib].get('response')[-1-ia]=='0':unfixed.append(m)
    if unfixed:errors.append(f'{len(unfixed)} new non-yielding receiving-lane merges')
    gaps = geometry_gaps(new)
    if gaps:
        errors.append(f'{len(gaps)} disconnected lane endpoints; maximum {max(g["gap_m"] for g in gaps):.3f} m')
    if movements(original) != normalized_moves(new):
        errors.append('road movements changed')
    other = [i for i in a if i not in target and plain(a[i]) != plain(b[i])]
    if other:
        errors.append('unrelated roads changed '+str(other))
    plans_a,plans_b = [plain(t) for t in original.findall('tlLogic')],[plain(t) for t in new.findall('tlLogic')]
    if plans_a != plans_b:
        errors.append('light programs changed')
    speed_changes = []
    for i in target:
        old_lanes = a[i].findall('lane')
        for k,l in enumerate(b[i].findall('lane')):
            old_index = k if case == 'flare' and i == flare.LAST else k+1
            fields = ('speed','allow','disallow') if case == 'flare' and i == flare.PREVIOUS else ('speed','length','shape','allow','disallow')
            if any(l.get(f) != old_lanes[old_index].get(f) for f in fields):
                speed_changes.append(i)
    if speed_changes:
        errors.append('retained lane settings changed '+str(speed_changes))
    old_free,raw_free = free_times(original),free_times(new)
    new_free = {p:values for pair,values in raw_free.items() if (p := flare.normalized(pair)) is not None}
    if case == 'flare':
        if abs(float(b[flare.PREVIOUS].find('lane').get('length'))+float(b[flare.TAIL].find('lane').get('length'))-float(a[flare.PREVIOUS].find('lane').get('length'))) > .001:
            errors.append('split road length changed')
    used = {(c.get('from'),c.get('fromLane')) for c in new.findall('connection')}
    before_sources = {c.get('from') for c in original.findall('connection')}
    for i,e in b.items():
        if i in before_sources or i == flare.TAIL:
            for l in e.findall('lane'):
                if (i,l.get('index')) not in used:
                    errors.append('new lane without exit '+l.get('id'))
    rows=[]
    for pair in sorted(old_free):
        x,y=old_free[pair],new_free[pair]
        rows.append(dict(from_edge=pair[0],to_edge=pair[1],before_links=len(x),after_links=len(y),
                         before_min_s=round(min(t for t,s in x),5),after_min_s=round(min(t for t,s in y),5),
                         before_max_s=round(max(t for t,s in x),5),after_max_s=round(max(t for t,s in y),5),
                         status='INVALID physical time: disconnected endpoints' if gaps else 'VERIFIED graph calculation'))
        before_speeds={speed for _,speeds in x for speed in speeds}
        if any(speed>max(before_speeds)+.00001 for _,speeds in y for speed in speeds):
            errors.append('new internal speed '+str(pair))
    with (HERE/f'evidence/{case}_movements.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    loads={}
    for name in ('before',case) if load else ():
        mem=memory()
        result=run([BIN/'sumo','-n',f'{name}.net.xml','--end','0','--no-step-log','true',
                    '--log',f'load-{name}.log'],WORK)
        text=result.stdout+result.stderr
        loads[name]=warning_lines(text)
        (WORK/f'load-{name}.console').write_text(text)
        (WORK/f'load-{name}.memory').write_text(mem)
    new_warnings=loads[case]-loads['before'] if load else collections.Counter()
    if not load:
        errors.append('SUMO load NOT RUN; static review cannot admit a candidate')
    if new_warnings:
        errors.append('new SUMO warnings '+str(dict(new_warnings)))
    report=dict(status='VERIFIED SOFTWARE TEST',case=case,load_checked=load,admitted=not errors,errors=errors,
                source_sha256=digest(WORK/'before.net.xml'),candidate_sha256=digest(WORK/f'{case}.net.xml'),
                movements_before=len(movements(original)),movements_after=len(normalized_moves(new)),raw_movements_after=len(movements(new)),
                unrelated_roads_changed=other,light_programs_unchanged=plans_a==plans_b,
                warnings={k:dict(v) for k,v in loads.items()},new_warnings=dict(new_warnings),
                baseline_structure_errors=structure(original),geometry_gaps=gaps,baseline_geometry_gaps=geometry_gaps(original))
    suffix='checks' if load else 'static_review'
    save(HERE/f'evidence/{case}_{suffix}.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('geometry_gaps','warnings')},ensure_ascii=False))
    return report


if __name__=='__main__':
    import sys
    report=check(sys.argv[1] if len(sys.argv)>1 else 'two',load='--static' not in sys.argv)
    if not report['admitted']:
        sys.exit(1)
