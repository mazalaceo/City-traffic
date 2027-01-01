"""Rebuild local lane links, then splice only whitelisted text blocks into v25p."""
import flare
import paths
import priority
import merges
import collections
import copy
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from common import BIN, DATA, HERE, TARGET, attrs, blocks, digest, opened, points, run, save, way, xml_text

WORK = HERE / 'work'


def plain(e):
    return e.tag, sorted(e.attrib.items()), [plain(c) for c in e]


def edges(root):
    return {e.get('id'):e for e in root.findall('edge') if not e.get('function')}


def movements(root):
    return {(c.get('from'), c.get('to')) for c in root.findall('connection') if not c.get('from').startswith(':')}


def reduced(index):
    return str(min(int(index) // 2, 1))


def normalized_moves(root):
    return {p for pair in movements(root) if (p := flare.normalized(pair)) is not None}


def prepare(case):
    original = ET.parse(WORK / 'before.net.xml').getroot()
    road = edges(original)
    target = {i for i in road if way(i) in TARGET}
    changes = target - {flare.LAST} if case == 'flare' else set(target)
    tree = ET.parse(WORK / 'plain.edg.xml')
    if case == 'flare':
        previous = next(e for e in tree.getroot().findall('edge') if e.get('id') == flare.PREVIOUS)
        prefix,tail,split_node = flare.split_edge(previous,plain=True)
        tree.getroot().remove(previous)
        tree.getroot().extend([prefix,tail])
    for e in tree.getroot().findall('edge'):
        if e.get('id') in changes:
            e.set('numLanes', '2')
            lanes = e.findall('lane')
            for l in lanes:
                e.remove(l)
            for k, old in enumerate(lanes[1:3]):
                old.set('index', str(k))
                e.append(old)
    tree.write(WORK / f'{case}.edg.xml', encoding='utf-8')
    def remap(c):
        c = copy.deepcopy(c)
        for field, lane in [('from','fromLane'),('to','toLane')]:
            if c.get(field) in changes and lane in c.attrib and not (case == 'flare' and field == 'from' and c.get('from') == flare.PREVIOUS):
                c.set(lane, reduced(c.get(lane)))
        if case == 'flare' and c.get('from') == flare.PREVIOUS:
            c.set('from',flare.TAIL)
        return c
    phases = {t.get('id'):[p.get('state') for p in t.findall('phase')] for t in original.findall('tlLogic')}
    for suffix in ('con', 'tll'):
        tree = ET.parse(WORK / f'plain.{suffix}.xml')
        root = tree.getroot()
        seen = {}
        for c in list(root):
            if c.tag != 'connection':
                continue
            if (c.get('from'), c.get('to')) == ('1428339667#1', '1010694249') and c.get('fromLane') in ('0', '3'):
                root.remove(c)
                continue
            new = remap(c)
            key = tuple(new.get(k) for k in ('from','to','fromLane','toLane'))
            root.remove(c)
            if key in seen:
                previous = seen[key]
                if suffix == 'tll':
                    states = phases[new.get('tl')]
                    assert all(s[int(new.get('linkIndex'))] == s[int(previous.get('linkIndex'))] for s in states), key
            else:
                root.append(new)
                seen[key] = new
        if case == 'flare' and suffix == 'con':
            for a,b in [('0','0'),('0','1'),('1','2'),('1','3')]:
                ET.SubElement(root,'connection',dict({'from':flare.PREVIOUS,'to':flare.TAIL,'fromLane':a,'toLane':b}))
        tree.write(WORK / f'{case}.{suffix}.xml', encoding='utf-8')
    # Keep every old boundary and stop line. Lane shapes are explicit in plain edges.
    tree = ET.parse(WORK / 'plain.nod.xml')
    nodes = {j.get('id'):j for j in original.findall('junction')}
    for j in tree.getroot().findall('node'):
        if j.get('id') in nodes and nodes[j.get('id')].get('shape'):
            j.set('shape', nodes[j.get('id')].get('shape'))
    if case == 'flare':
        tree.getroot().append(split_node)
    tree.write(WORK / f'{case}.nod.xml', encoding='utf-8')
    command = [BIN / 'netconvert', '-n', f'{case}.nod.xml', '-e', f'{case}.edg.xml',
               '-x', f'{case}.con.xml', '-i', f'{case}.tll.xml', '-t', 'plain.typ.xml',
               '--offset.disable-normalization', 'true', '--no-turnarounds', 'true',
               '-o', f'{case}.drawn.xml']
    result = run(command, WORK)
    (WORK / f'{case}.build.log').write_text(result.stdout + result.stderr)
    new = ET.parse(WORK / f'{case}.drawn.xml').getroot()
    assert normalized_moves(new) == movements(original), ('movements changed', movements(original)-movements(new), movements(new)-movements(original))
    return original, new, target


def junction_of(tag, a, ends):
    if tag == 'edge' and a.get('function'):
        return a['id'][1:].rsplit('_', 1)[0]
    if tag == 'junction':
        return a['id'][1:].rsplit('_', 2)[0] if a['id'].startswith(':') else a['id']
    if tag == 'connection':
        return a['from'][1:].rsplit('_', 1)[0] if a['from'].startswith(':') else ends.get(a['from'], ('', ''))[1]
    return None


def transplant(original, drawn, target, source, out, case='two'):
    road = edges(original)
    ends = {i:(e.get('from'),e.get('to')) for i,e in road.items()}
    affected = {j for i in target for j in ends[i]}
    changes = target - {flare.LAST} if case == 'flare' else set(target)
    if case == 'flare':
        ends[flare.TAIL] = (flare.NODE,road[flare.PREVIOUS].get('to'))
        affected.add(flare.NODE)
    replacement = collections.defaultdict(list)
    # Direct road patch: central old lanes 1 and 2 survive, becoming 0 and 1.
    for i in target:
        e = copy.deepcopy(road[i])
        if case == 'flare' and i == flare.LAST:
            continue
        if case == 'flare' and i == flare.PREVIOUS:
            e,tail,_ = flare.split_edge(e)
        lanes = e.findall('lane')
        for l in lanes:
            e.remove(l)
        for k,l in enumerate(lanes[1:3]):
            l.set('id', i + '_' + str(k))
            l.set('index', str(k))
            e.append(l)
        replacement['road',i].append(xml_text(e))
        if case == 'flare' and i == flare.PREVIOUS:
            replacement['road',i].append(xml_text(tail))
    kept={i:copy.deepcopy(e) for i,e in road.items()}
    for (kind,i),texts in replacement.items():
        if kind=='road':
            for text in texts:
                e=ET.fromstring(text);kept[e.get('id')]=e
    kept_lanes={l.get('id'):l for e in kept.values() for l in e.findall('lane')}
    mapping=[]
    # Preserve original internal speeds using the old lane link corresponding to each new link.
    old_inner = {l.get('id'):l for e in original.findall('edge') if e.get('function') for l in e.findall('lane')}
    new_inner = {l.get('id'):l for e in drawn.findall('edge') if e.get('function') for l in e.findall('lane')}
    old_links = collections.defaultdict(list)
    for c in original.findall('connection'):
        if c.get('from').startswith(':'):
            continue
        key = tuple(reduced(c.get(k)) if c.get(roadkey) in changes and not (case == 'flare' and roadkey == 'from' and c.get('from') == flare.PREVIOUS) else c.get(k)
                    for roadkey,k in [('from','fromLane'),('to','toLane')])
        source_id = flare.TAIL if case == 'flare' and c.get('from') == flare.PREVIOUS else c.get('from')
        old_links[source_id,c.get('to'),*key].append(c)
    def via_chain(root, connection):
        onward = {(c.get('from')+'_'+c.get('fromLane'),c.get('to'),c.get('toLane')):c
                  for c in root.findall('connection') if c.get('from').startswith(':')}
        via, chain = connection.get('via'), []
        while via:
            assert via not in chain
            chain.append(via)
            via = onward[via,connection.get('to'),connection.get('toLane')].get('via')
        return chain
    for c in drawn.findall('connection'):
        if c.get('from').startswith(':') or not c.get('via'):
            continue
        if case == 'flare' and (c.get('from'),c.get('to')) == (flare.PREVIOUS,flare.TAIL):
            chain=via_chain(drawn,c)
            start=points(kept_lanes[c.get('from')+'_'+c.get('fromLane')].get('shape'))[-1]
            end=points(kept_lanes[c.get('to')+'_'+c.get('toLane')].get('shape'))[0]
            for lane,part in zip(chain,paths.sections([start,end],len(chain))):
                paths.assign(new_inner[lane],part,16.67,max(paths.length(part),.01))
            continue
        choices = old_links[c.get('from'),c.get('to'),c.get('fromLane'),c.get('toLane')]
        assert choices, c.attrib
        # Prefer the represented physical lane nearest the retained central lane.
        old = min(choices,key=lambda q:sum(abs(int(q.get(f))-int(c.get(f))) for f in ('fromLane','toLane')))
        old_chain,new_chain=via_chain(original,old),via_chain(drawn,c)
        curve=[]
        for lane in old_chain:
            part=points(old_inner[lane].get('shape'))
            curve+=part if not curve else part[1:]
        start=points(kept_lanes[c.get('from')+'_'+c.get('fromLane')].get('shape'))[-1]
        end=points(kept_lanes[c.get('to')+'_'+c.get('toLane')].get('shape'))[0]
        moved=paths.smooth_path(curve,start,end)
        if paths.has_loop(moved):
            raise ValueError('Old path displacement creates a loop: '+str(c.attrib))
        old_time=sum(float(old_inner[l].get('length'))/float(old_inner[l].get('speed')) for l in old_chain)
        speed=min(min(float(old_inner[l].get('speed')) for l in old_chain),paths.length(moved)/old_time)
        parts=paths.sections(moved,len(new_chain))
        if len(old_chain)==len(new_chain) and len(old_chain)>1:
            cuts=[0]
            total=paths.length(curve)
            for old_lane in old_chain[:-1]:
                wait=points(old_inner[old_lane].get('shape'))[-1]
                k=min(range(len(curve)),key=lambda n:math.dist(curve[n],wait))
                u=paths.length(curve[:k+1])/total;w=u*u*(3-2*u)
                place=tuple(wait[d]+(1-w)*(start[d]-curve[0][d])+w*(end[d]-curve[-1][d]) for d in (0,1))
                cuts.append(min(range(cuts[-1]+1,len(moved)),key=lambda n:math.dist(moved[n],place)))
            cuts.append(len(moved)-1)
            parts=[moved[a:b+1] for a,b in zip(cuts,cuts[1:])]
        for lane,part in zip(new_chain,parts):
            paths.assign(new_inner[lane],part,speed,max(paths.length(part),.01))
        mapping.append(dict(new=[c.get(k) for k in ('from','to','fromLane','toLane')],
                            old=[old.get(k) for k in ('from','to','fromLane','toLane')]))
    # Internal waiting junctions must stand on their rebuilt incoming lane end.
    for j in drawn.findall('junction'):
        if j.get('id','').startswith(':'):
            incoming=j.get('incLanes','').split()
            if incoming and incoming[0] in new_inner:
                x,y=points(new_inner[incoming[0]].get('shape'))[-1]
                j.set('x',str(x));j.set('y',str(y))
    converter_priority=priority.compare(original,drawn,mapping)
    save(HERE/f'evidence/{case}_converter_priority.json',converter_priority)
    priority.restore(original,drawn,mapping)
    rules=merges.apply(drawn)
    save(HERE/f'evidence/{case}_merge_rules.json',rules)
    save(HERE/f'evidence/{case}_path_mapping.json',mapping)
    for e in drawn:
        a = e.attrib
        node = junction_of(e.tag, a, ends)
        if node not in affected:
            continue
        if e.tag == 'edge' and not e.get('function'):
            continue
        if e.tag == 'tlLogic':
            continue
        replacement[e.tag,node].append(xml_text(e))
    if '.full.' in out.name:
        import gzip
        payload = dict(status='ASSUMED lane allocation; REPORTED city source in PLAN.md',
                       source_sha256=digest(source),case=case,
                       replacements=[dict(kind=k[0],id=k[1],text=''.join(v)) for k,v in sorted(replacement.items())])
        with gzip.open(HERE/f'evidence/{case}.patch.json.gz','wt',encoding='utf-8') as patch_file:
            json.dump(payload,patch_file,ensure_ascii=False,separators=(',',':'))
    placed, old_hash, new_hash = set(), hashlib.sha256(), hashlib.sha256()
    unchanged_bytes = changed_blocks = 0
    with opened(out, 'wt') as f:
        for tag,text in blocks(source):
            if case == 'flare' and tag == 'edge' and 'function' not in attrs(text) and ('edge',flare.NODE) not in placed:
                f.writelines(replacement['edge',flare.NODE]);placed.add(('edge',flare.NODE))
            if case == 'flare' and tag == 'connection' and ('junction',flare.NODE) not in placed:
                f.writelines(replacement['junction',flare.NODE])
                placed.add(('junction',flare.NODE))
            if case == 'flare' and not tag and text.startswith('</net') and ('connection',flare.NODE) not in placed:
                for sort in ('edge','connection'):
                    key_new = (sort,flare.NODE)
                    if key_new in replacement and key_new not in placed:
                        f.writelines(replacement[key_new]);placed.add(key_new)
            a = attrs(text)
            node = junction_of(tag,a,ends) if tag in ('connection','junction') or tag == 'edge' and a.get('function') else None
            # Source connections outside the cut-out have sources not in `ends`.
            key = ('road',a['id']) if tag == 'edge' and a.get('id') in target else (tag,node)
            if key in replacement:
                if key not in placed:
                    f.writelines(replacement[key])
                    placed.add(key)
                changed_blocks += 1
            elif node in affected and tag in ('edge','junction','connection'):
                changed_blocks += 1
            else:
                f.write(text)
                b = text.encode()
                old_hash.update(b)
                new_hash.update(b)
                unchanged_bytes += len(b)
    assert placed == set(replacement), sorted(set(replacement)-placed)
    return dict(unchanged_bytes=unchanged_bytes, unchanged_sha256=old_hash.hexdigest(),
                copied_sha256=new_hash.hexdigest(), replaced_old_blocks=changed_blocks,
                target_edges=sorted(target), affected_junctions=sorted(affected))


def main():
    import sys
    case = sys.argv[1] if len(sys.argv)>1 else 'two'
    original,new,target = prepare(case)
    source = DATA / 'v25p/working.net.xml.gz'
    # Build a small patched version first. Full-map splicing is done after local gates.
    proof = transplant(original,new,target,WORK/'before.net.xml',WORK/f'{case}.net.xml',case)
    save(HERE/f'evidence/{case}_patch.json',dict(status='VERIFIED construction, admission pending',**proof))
    print('VERIFIED candidate constructed:',len(target),'edges; local gates pending')


if __name__ == '__main__':
    main()
