"""Join two crossings that stand so close that no car fits between them, and change nothing else in the map.

The converter (netconvert) draws the joined crossing on a cut-out; only that crossing, the ends of the streets that touch it and their turning
movements are copied into the source map. Refused: a pair with a traffic light, or a join that adds or loses a possible way through the pair."""
import collections, re, sys, xml.etree.ElementTree as ET
from pathlib import Path
from common import BIN, attrs, blocks, replace, run, write_map


def ways_through(parts, nodes):
    """All (street in, street out) pairs that a car can drive through the group of crossings without turning back inside it."""
    ends = {a['id']: (a['from'], a['to']) for g, t in parts if g == 'edge' and 'from' in (a := attrs(t))}
    nxt = collections.defaultdict(set)
    for g, t in parts:
        if g == 'connection' and not (a := attrs(t))['from'].startswith(':'): nxt[a['from']].add(a['to'])
    result = set()
    for e, (u, v) in ends.items():
        if v not in nodes or u in nodes: continue
        todo, seen = [e], set()
        while todo:
            for n in nxt[todo.pop()]:
                if ends[n][1] in nodes and ends[n][0] in nodes:
                    if n not in seen: seen.add(n); todo.append(n)
                else: result.add((e, n))
    return result


def join(source, pair, name, target, work):
    pair = set(pair); work = Path(work); work.mkdir(parents=True, exist_ok=True); head, parts = blocks(source); E = {attrs(t)['id']: attrs(t) for g, t in parts if g == 'edge' and 'from' in attrs(t)}
    if any(g == 'junction' and attrs(t)['id'] in pair and attrs(t)['type'].startswith('traffic_light') for g, t in parts): raise ValueError('a light: needs its own plan')
    inner = {e for e, a in E.items() if {a['from'], a['to']} <= pair}; arms = {e for e, a in E.items() if {a['from'], a['to']} & pair} - inner
    (work / 'join.nod.xml').write_text(f'<nodes><join nodes="{" ".join(sorted(pair))}" id="{name}"/></nodes>')
    run([BIN / 'netconvert', '--sumo-net-file', Path(source).resolve(), '--node-files', (work / 'join.nod.xml').resolve(), '--output-file', (work / 'drawing.net.xml').resolve(),
         '--offset.disable-normalization', 'true', '--geometry.remove', 'false', '--no-turnarounds', 'true'], work)
    _, drawing = blocks(work / 'drawing.net.xml'); drawn = {attrs(t)['id']: t for g, t in drawing if g == 'edge' and 'from' in attrs(t)}
    into = {e for e in arms if E[e]['to'] in pair}; own = lambda i, n: any(i.startswith(f':{k}_') for k in n)
    add, moved = collections.defaultdict(list), {}
    for g, t in drawing:
        a = attrs(t)
        if g in ('edge', 'junction') and (own(a['id'], [name]) or a['id'] == name) or g == 'connection' and (a['from'] in into or own(a['from'], [name])): add[g].append((g, t))
    out, done = [], set()
    for g, t in parts:
        a = attrs(t)
        if g in add and g not in done: out += add[g]; done.add(g)
        if g in ('edge', 'junction') and own(a['id'], pair) or a.get('id') in inner or g == 'junction' and a['id'] in pair: continue
        if g == 'connection' and (a['from'] in into | inner or own(a['from'], pair)): continue
        if g == 'edge' and a['id'] in arms:
            old, new = ET.fromstring(t).findall('lane'), ET.fromstring(drawn[a['id']]).findall('lane')
            if len(old) != len(new) or any(o.get(k) != n.get(k) for o, n in zip(old, new) for k in ('speed', 'allow', 'disallow')): raise ValueError('lanes changed on ' + a['id'])
            it = iter(new); moved[a['id']] = round(float(new[0].get('length')) - float(old[0].get('length')), 2)
            t = re.sub(r'<lane [^\n]*', lambda m: (n := next(it), replace(replace(m[0], 'shape', n.get('shape')), 'length', n.get('length')))[1], t)
            i = t.index('\n') if '\n' in t else len(t); first = t[:i]
            for k in ('from', 'to'):
                if a[k] in pair: first = replace(first, k, name)
            t = first + t[i:]
        out.append((g, t))
    write_map(target, head, out); before, after = ways_through(parts, pair), ways_through(blocks(target)[1], {name})
    back = {(a, b) for a, b in before ^ after if E[a]['from'] == E[b]['to'] and E[a]['to'] in pair}          # turning back into the same street is not counted
    if (before ^ after) - back: raise ValueError(f'ways through the pair changed: lost {sorted(before - after)} new {sorted(after - before)}')
    return dict(pair=sorted(pair), removed_streets=sorted(inner), street_length_change_m=moved, ways_through=len(after))


if __name__ == '__main__': print(join(sys.argv[1], sys.argv[2].split(','), sys.argv[3], sys.argv[4], sys.argv[5]))
