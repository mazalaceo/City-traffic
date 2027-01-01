"""Local drawings, exact source-byte patches and structural acceptance checks."""

import copy
import gzip
import hashlib
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from common import BIN, SITES, Network, blocks, checksum, connection_key, dump, shape_text, write_xml, xy


def require(ok, text):
    if not ok:
        raise ValueError(text)


def bearing(a, b):
    d = math.dist(a, b)
    require(d > 0, 'Zero-length reference line')
    return (b[0]-a[0])/d, (b[1]-a[1])/d


def room_shapes(net, nodes):
    """Street-width rectangles, with no fitted length or traffic information."""
    from shapely.geometry import LineString, Polygon
    connectors = {k: e for k, e in net.normal.items() if e.get('from') in nodes and e.get('to') in nodes}
    shapes, facts = {}, []
    for node in sorted(nodes):
        incident = [e for e in connectors.values() if node in (e.get('from'), e.get('to'))]
        # Use each connector axis; a shared node needs the union of its outlines.
        outlines = []
        for connector in incident:
            a, b = net.coord(connector.get('from')), net.coord(connector.get('to'))
            axis = bearing(a, b)
            crossing = []
            for e in net.normal.values():
                if e.get('id') in connectors or node not in (e.get('from'), e.get('to')):
                    continue
                reference = xy(e.get('shape')) if e.get('shape') else [net.coord(e.get('from')), net.coord(e.get('to'))]
                direction = bearing(reference[-2], reference[-1]) if e.get('to') == node else bearing(reference[0], reference[1])
                sine = abs(axis[0]*direction[1] - axis[1]*direction[0])
                if sine >= math.sin(math.radians(20)):
                    crossing.append((sum(net.width(e, l) for l in e.findall('lane')), e.get('id'), direction))
            require(crossing, 'No crossing roadway supports ROOM at ' + node)
            width, road, t = max(crossing)
            half_width = width/2
            # Opposing connector directions occupy adjacent lanes, not the same strip.
            connector_width = sum(sum(net.width(e,l) for l in e.findall('lane')) for e in incident
                                  if {e.get('from'), e.get('to')} == {connector.get('from'), connector.get('to')})
            sine = abs(axis[0]*t[1] - axis[1]*t[0])
            cosine = abs(axis[0]*t[0] + axis[1]*t[1])
            half_length = (connector_width/2 + half_width*cosine)/sine
            x, y = net.coord(node)
            polygon = Polygon([(x+t[0]*i*half_length-t[1]*k*half_width,
                                y+t[1]*i*half_length+t[0]*k*half_width)
                               for i,k in ((-1,-1),(1,-1),(1,1),(-1,1))])
            outlines.append(polygon)
            facts.append(dict(node=node, connector=connector.get('id'), crossing_road=road,
                              crossing_width_m=width, connector_width_m=connector_width,
                              half_length_m=half_length, half_width_m=half_width))
        from shapely.ops import unary_union
        shape = unary_union(outlines).convex_hull
        shapes[node] = list(shape.exterior.coords)[:-1]
    gaps = []
    for key, edge in connectors.items():
        a, b = edge.get('from'), edge.get('to')
        line = LineString([net.coord(a),net.coord(b)])
        left = line.difference(Polygon(shapes[a]).union(Polygon(shapes[b]))).length
        gaps.append(dict(edge=key, centre_distance_m=line.length, free_centreline_m=left,
                         fits_car=left >= 7.5))
    return shapes, facts, gaps


def compose(net, nodes, lane_changes=False):
    """Old lane-to-lane paths and every signal gate they cross."""
    local = {k: e for k,e in net.normal.items() if e.get('from') in nodes or e.get('to') in nodes}
    incoming = {k for k,e in local.items() if e.get('from') not in nodes}
    result = []
    def walk(path, edges):
        c = path[-1]
        edge, lane = c.get('to'), c.get('toLane')
        if local[edge].get('to') not in nodes:
            result.append(dict(key=(path[0].get('from'),path[0].get('fromLane'),edge,lane),
                               edges=edges, turns=[connection_key(t) for t in path],
                               gates=[dict(tl=t.get('tl'),index=int(t.get('linkIndex'))) for t in path if t.get('tl')]))
            return
        lanes = [l.get('index') for l in local[edge].findall('lane')] if lane_changes else [lane]
        for next_lane in lanes:
            for nxt in net.outgoing[edge,next_lane]:
                if nxt.get('to') not in local:
                    continue
                require(nxt.get('to') not in edges, 'Local cycle requires explicit handling')
                walk(path+[nxt],edges+[nxt.get('to')])
    for edge in sorted(incoming):
        for lane in local[edge].findall('lane'):
            for c in net.outgoing[edge,lane.get('index')]:
                if c.get('to') in local:
                    walk([c],[edge,c.get('to')])
    return result


def gate_problems(net, records):
    out = []
    for record in records:
        gates = record['gates']
        words = [(g['tl'], ''.join(p.get('state')[g['index']] for p in net.lights[g['tl']].findall('phase'))) for g in gates]
        if len(set(words)) > 1:
            states = [[p.get('state')[g['index']] for p in net.lights[g['tl']].findall('phase')] for g in gates]
            out.append(dict(edges=record['edges'], lanes=record['key'], gates=gates, phase_states=states,
                            any_simultaneous_green=any(all(s[i] in 'Gg' for s in states) for i in range(len(states[0])))))
    return out


def convert(source, target, nodes_path, log):
    cmd = [str(BIN/'netconvert'), '-s', str(source), '-n', str(nodes_path),
           '--offset.disable-normalization', '-o', str(target)]
    result = subprocess.run(cmd,capture_output=True,text=True,timeout=1190)
    # Local paths only; source configuration paths are not copied to evidence.
    log.write_text(result.stdout+result.stderr)
    require(result.returncode == 0, 'Local netconvert failed; see generated work log')


def key(tag, e):
    if tag == 'connection':
        return (tag, *connection_key(e))
    if tag == 'tlLogic':
        return tag, e.get('id'), e.get('programID')
    return tag, e.get('id')


def owner(tag, e, normal):
    if tag == 'edge' and not e.get('from'):
        return e.get('id')[1:].rsplit('_',1)[0]
    if tag == 'junction':
        return e.get('id')[1:].rsplit('_',2)[0] if e.get('type') == 'internal' else e.get('id')
    if tag == 'connection':
        a = e.get('from')
        return a[1:].rsplit('_',1)[0] if a.startswith(':') else normal.get(a,ET.Element('edge')).get('to')
    return None


def trimmed_road(old, drawn, at_start, at_end):
    """Keep the far end and all original attributes except geometry and length."""
    old, drawn = copy.deepcopy(old), copy.deepcopy(drawn)
    if at_start and at_end:
        require([l.get('id') for l in old.findall('lane')] == [l.get('id') for l in drawn.findall('lane')], 'Lane set changed')
        for a,b in zip(old.findall('lane'),drawn.findall('lane')):
            require(all(a.get(k)==b.get(k) for k in ('speed','allow','disallow','width')), 'Lane attributes changed')
            a.set('shape',b.get('shape'))
            a.set('length',b.get('length'))
        old.set('from',drawn.get('from'))
        old.set('to',drawn.get('to'))
        return old
    require([l.get('id') for l in old.findall('lane')] == [l.get('id') for l in drawn.findall('lane')], 'Lane set changed')
    from shapely.geometry import LineString, Point
    changes = []
    for a,b in zip(old.findall('lane'),drawn.findall('lane')):
        require(all(a.get(k)==b.get(k) for k in ('speed','allow','disallow','width')), 'Lane attributes changed')
        points, newpoints = xy(a.get('shape')), xy(b.get('shape'))
        old_length = LineString(points).length
        def move(points,end):
            # Project onto the old line; only retain points before the new end.
            line = LineString(points)
            projected = line.project(Point(end))
            total = line.length
            if projected >= total-0.01:
                return points[:-1]+[end] if math.dist(points[-1],end)<0.02 else points+[end]
            kept, distance = [points[0]],0.0
            for p,q in zip(points,points[1:]):
                distance += math.dist(p,q)
                if distance < projected-0.01:
                    kept.append(q)
            return kept+[end]
        if at_end:
            points = move(points,newpoints[-1])
        if at_start:
            points = move(points[::-1],newpoints[0])[::-1]
        require(len(points)>=2 and LineString(points).length>0, 'Invalid road geometry')
        a.set('shape',shape_text(points))
        changes.append(LineString(points).length-old_length)
    delta = sum(changes)/len(changes)
    for lane in old.findall('lane'):
        require(float(lane.get('length'))+delta>0, 'Negative road length')
        lane.set('length',f"{float(lane.get('length'))+delta:.2f}")
    if at_start:
        old.set('from',drawn.get('from'))
    if at_end:
        old.set('to',drawn.get('to'))
    return old


def sparse_patch(original, candidate, nodes, joined):
    """Generate allowed replacements only. Other source blocks remain untouched."""
    newnodes = {joined} if joined else nodes
    connectors = {k for k,e in original.normal.items() if e.get('from') in nodes and e.get('to') in nodes}
    patches, additions = {}, []
    for tag, text in blocks(original.path):
        if tag in ('', 'header'):
            continue
        e = ET.fromstring(text)
        k = key(tag,e)
        place = owner(tag,e,original.normal)
        if place in nodes:
            patches[k] = None
        elif tag == 'edge' and e.get('id') in connectors and joined:
            patches[k] = None
        elif tag == 'edge' and e.get('from') and {e.get('from'),e.get('to')} & nodes:
            require(e.get('id') in candidate.normal, 'Incident road missing')
            moved = trimmed_road(e,candidate.normal[e.get('id')],e.get('from') in nodes,e.get('to') in nodes)
            patches[k] = ET.tostring(moved,encoding='unicode')
    for tag,text in blocks(candidate.path):
        if tag in ('','header'):
            continue
        e = ET.fromstring(text)
        if owner(tag,e,candidate.normal) in newnodes:
            k = key(tag,e)
            if k in patches:
                patches[k] = text.strip()
            else:
                additions.append((tag,text.strip()))
    return patches, additions



def preserved_road(old, new, at_start, at_end):
    """Independently check all road fields that a patch is forbidden to change."""
    a, b = dict(old.attrib), dict(new.attrib)
    if at_start:
        a.pop('from', None)
        b.pop('from', None)
    if at_end:
        a.pop('to', None)
        b.pop('to', None)
    require(a == b, 'Forbidden road attribute changed')
    before, after = old.findall('lane'), new.findall('lane')
    require(len(before) == len(after), 'Lane count changed')
    for old_lane, new_lane in zip(before, after):
        a, b = dict(old_lane.attrib), dict(new_lane.attrib)
        for field in ('shape', 'length'):
            a.pop(field, None)
            b.pop(field, None)
        require(a == b, 'Forbidden lane attribute changed')
        x, y = xy(old_lane.get('shape')), xy(new_lane.get('shape'))
        if not at_start:
            require(x[0] == y[0], 'Outer start endpoint changed')
        if not at_end:
            require(x[-1] == y[-1], 'Outer end endpoint changed')
    return True


def materialize(source, target, patches, additions):
    """Write unchanged source chunks literally, inserting new groups by tag."""
    indentation = next(re.match(r' +', text)[0] for tag,text in blocks(source) if tag not in ('','header'))
    def rendered(value):
        element = ET.fromstring(value)
        ET.indent(element, space=indentation, level=1)
        return indentation+ET.tostring(element, encoding='unicode').strip()+'\n'
    remaining = defaultdict(list)
    for tag,text in additions:
        remaining[tag].append(text)
    outside_before, outside_after = hashlib.sha256(), hashlib.sha256()
    changed, used = 0,set()
    with gzip.open(target,'wt',encoding='utf-8',newline='') as dest:
        previous = None
        for tag,text in blocks(source):
            if previous and tag and tag != previous and remaining[previous]:
                for value in remaining.pop(previous):
                    dest.write(rendered(value))
            if tag not in ('','header'):
                k = key(tag,ET.fromstring(text))
                if k in patches:
                    used.add(k)
                    value = patches[k]
                    if value is not None:
                        dest.write(rendered(value))
                    changed += 1
                else:
                    dest.write(text)
                    outside_before.update(text.encode())
                    outside_after.update(text.encode())
                previous = tag
            else:
                if text.strip() == '</net>':
                    require(not any(remaining.values()),'Unplaced additions')
                dest.write(text)
                outside_before.update(text.encode())
                outside_after.update(text.encode())
    require(used == set(patches),'Patch references absent element')
    # Independent second read verifies the resulting byte sequence outside replacements.
    digest = hashlib.sha256()
    added_keys = {key(tag,ET.fromstring(t)) for tag,t in additions}
    skip_keys = set(patches)|added_keys
    for tag,text in blocks(target):
        if tag not in ('','header') and key(tag,ET.fromstring(text)) in skip_keys:
            continue
        digest.update(text.encode())
    require(digest.hexdigest()==outside_before.hexdigest(),'Outside bytes differ')
    return dict(replaced_source_elements=changed,added_elements=len(additions),
                outside_sha256=digest.hexdigest(),outside_bytes_identical=True,output_sha256=checksum(target))


def local_checks(old, new, nodes, joined=None):
    """Reject changed paths, gates, lanes, speeds, or programmes."""
    problems = []
    def programme(v):
        return v.tag, sorted(v.attrib.items()), [programme(c) for c in v]
    if {k:programme(v) for k,v in old.lights.items()} != {k:programme(v) for k,v in new.lights.items()}:
        problems.append('Light programme XML differs')
    for name,e in old.normal.items():
        if e.get('from') in nodes and e.get('to') in nodes and joined:
            continue
        other = new.normal.get(name)
        if other is None:
            problems.append('Road lost: '+name)
            continue
        attrs = ('index','speed','width','allow','disallow')
        if [[l.get(k) for k in attrs] for l in e.findall('lane')] != [[l.get(k) for k in attrs] for l in other.findall('lane')]:
            problems.append('Lane attributes differ: '+name)
    old_records = compose(old,nodes,True)
    expected = {tuple(r['key']) for r in old_records}
    actual = {connection_key(c) for c in new.connections if c.get('from') in new.normal}
    if joined:
        if expected-actual:
            problems.append(f'{len(expected-actual)} old lane paths missing')
        if actual-expected:
            problems.append(f'{len(actual-expected)} lane paths added')
    else:
        before = {connection_key(c): (c.get('tl'),c.get('linkIndex'),c.get('state')) for c in old.connections if c.get('from') in old.normal}
        after = {connection_key(c): (c.get('tl'),c.get('linkIndex'),c.get('state')) for c in new.connections if c.get('from') in new.normal}
        if before != after:
            problems.append('Original lane turns, priority states or lamp assignments differ')
        for node in nodes:
            a = [r.attrib for r in old.nodes[node].findall('request')]
            b = [r.attrib for r in new.nodes[node].findall('request')]
            if a != b:
                problems.append('Right-of-way request table differs: '+node)
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'checks'))
    import signals
    issues = signals.find_conflicts(str(new.path))
    errors = [r for r in issues if r['severity']=='error']
    if errors:
        problems.append(f'{len(errors)} signal check errors')
    return dict(problems=problems,expected_lane_paths=len(expected),
                missing_lane_paths=sorted(expected-actual) if joined else [],
                added_lane_paths=sorted(actual-expected) if joined else [],signal_findings=issues)


def prepare(data,out,work):
    summary = {}
    for site,nodes in SITES.items():
        folder = work/site
        source = folder/'site.net.xml'
        old = Network(source)
        shapes, widthfacts, gaps = room_shapes(old,nodes)
        room_possible = all(g['fits_car'] for g in gaps)
        node_root = ET.Element('nodes')
        for node,points in shapes.items():
            ET.SubElement(node_root,'node',id=node,shape=shape_text(points))
        node_path = folder/'room.nod.xml'
        write_xml(node_path,node_root)
        target = folder/'room.local.net.xml'
        convert(source,target,node_path,folder/'room_build.log')
        new = Network(target)
        for g in gaps:
            g['drawn_lengths_m'] = [float(l.get('length')) for l in new.normal[g['edge']].findall('lane')]
            g['fits_car'] = g['fits_car'] and min(g['drawn_lengths_m'])>=7.5
        room_possible = room_possible and all(g['fits_car'] for g in gaps)
        checks = local_checks(old,new,nodes)
        room = dict(status='ASSUMED street-width drawing; VERIFIED geometry/check outputs',
                    exists=room_possible,width_facts=widthfacts,gaps=gaps,checks=checks,
                    eligible=room_possible and not checks['problems'])
        if not room_possible:
            room['decision']='ROOM does not exist for the complete site: at least one connector cannot store 7.5 m'
        records = compose(old,nodes,True)
        incompatibilities = gate_problems(old,records)
        join_id = 'short_links_'+site
        joins = ET.Element('nodes')
        ET.SubElement(joins,'join',id=join_id,nodes=' '.join(sorted(nodes)))
        join_path = folder/'joined.nod.xml'
        write_xml(join_path,joins)
        joined_file = folder/'joined.local.net.xml'
        convert(source,joined_file,join_path,folder/'joined_build.log')
        new_join = Network(joined_file)
        joinchecks = local_checks(old,new_join,nodes,join_id)
        if incompatibilities:
            joinchecks['problems'].insert(0,f'{len(incompatibilities)} composed lane paths cross unequal signal gate states')
        joined = dict(status='ASSUMED local converter trial; VERIFIED constraint failures',
                      gates_incompatible=incompatibilities,checks=joinchecks,eligible=not joinchecks['problems'])
        # Materialize review copies even when rejected; filenames carry that result.
        for kind,candidate,record,joined_node in (('room',new,room,None),('joined',new_join,joined,join_id)):
            patches,additions = sparse_patch(old,candidate,nodes,joined_node)
            sparse = dict(status='VERIFIED restricted patch; candidate eligibility is separate',
                          source_map_sha256=checksum(data/'v25p/working.net.xml.gz'),
                          replacements=[dict(key=list(k),text=v) for k,v in patches.items()],additions=additions)
            dump(out/f'{site}_{kind}_patch.json',sparse)
            # Patches from the site carry exact source IDs; byte check uses the city itself.
            city_map = work/f'{site}_{kind}.rejected.net.xml.gz'
            proof = materialize(data/'v25p/working.net.xml.gz',city_map,patches,additions)
            record['city_patch'] = proof
            record['city_file'] = city_map.name
        summary[site] = dict(room=room,joined=joined)
        print('VERIFIED drawings',site,'ROOM exists',room_possible,'eligible',room['eligible'],
              'JOINED eligible',joined['eligible'],'gate incompatibilities',len(incompatibilities),flush=True)
    dump(out/'drawings.json',summary)
