"""Join two crossings that stand so close that no car fits between them, and change nothing else in the map.

The converter (netconvert) draws the joined crossing on a cut-out; only that crossing, the ends of the streets that touch it and their turning
movements are copied into the source map. Refused: a pair with a traffic light, or a join that adds or loses a possible way through the pair."""
import collections, re, sys, xml.etree.ElementTree as ET
from pathlib import Path
from model import BIN, attrs, blocks, replace, run, write_map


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
    """Compatibility entry: use all group gates and the checked review graft."""
    from model import HERE
    from join_groups import join_many
    from publish import publish
    source, target, work = Path(source).resolve(), Path(target).resolve(), Path(work).resolve()
    from cut_area import network
    from model import Network
    net = Network(blocks(source)[1])
    pair = sorted(set(pair))
    if set(pair)-net.nodes.keys():
        raise ValueError('unknown node')
    case = work / name
    case.mkdir(parents=True, exist_ok=True)
    x = sum(float(net.nodes[n]['x']) for n in pair) / len(pair)
    y = sum(float(net.nodes[n]['y']) for n in pair) / len(pair)
    cut = case / 'before.net.xml.gz'
    network(source, cut, rect=(x-300, y-300, x+300, y+300))
    reports = join_many(source, [dict(id=name, nodes=pair, source=str(cut))], work / 'drawing')
    report = reports[name]
    if report['status'] != 'GATES_PASSED':
        raise ValueError(report['reason'])
    # The generic patch merger receives the explicit local source for this wrapper.
    report['local_before'] = str(cut.relative_to(HERE))
    return publish(source, target, reports)


if __name__ == '__main__':
    print(join(sys.argv[1], sys.argv[2].split(','), sys.argv[3], sys.argv[4], sys.argv[5]))
