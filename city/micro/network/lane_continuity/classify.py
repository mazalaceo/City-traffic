"""Evidence for every movement and a whole-net check for displaced faults."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

from simulate import CHANGES
from prepare import index
from patches import link, normal_links
import shortlanes
from survey import rank, group


def forced(edges, links):
    """Feed the project gate only car links touching short roads.

    A long-to-long link cannot start, extend or end a short chain.
    The index already excludes U-turns and closed lanes.
    """
    net = SimpleNamespace(edges={}, lanes={}, links=[])
    for (a, b), choices in links.items():
        if min(edges[a][3], edges[b][3]) >= shortlanes.SHORT:
            continue
        for i, j in choices:
            for e, k in ((a, i), (b, j)):
                net.edges[e] = dict(function='')
                net.lanes[f'{e}_{k}'] = dict(index=k, edge=e, length=edges[e][3])
            net.links.append(dict(frm=a, to=b, from_lane=f'{a}_{i}', to_lane=f'{b}_{j}',
                                  crossing=False, dir='s'))  # retained directions are all non-U
    return {' '.join(f['roads']): f['changes'] for f in shortlanes.find(net, set())}


def global_check(work, edges, links, before):
    """Change just the links found in each finished trial, one site at a time."""
    for site in CHANGES:
        directory = work / str(site)
        delta = Counter()
        for side, sign in [('before', -1), ('after', 1)]:
            root = ET.parse(directory / (side + '.net.xml'))
            for c in normal_links(root):
                delta[link(c)] += sign
        modified = links.copy()
        for (a, b, i, j), step in delta.items():
            if step:
                if i in edges[a][4] or j in edges[b][4]:
                    raise ValueError('Closed lane')
                choices = list(modified[a, b])
                if step == -1:
                    choices.remove((i, j))
                elif step == 1:
                    choices.append((i, j))
                else:
                    raise ValueError('Repeated link')
                modified[a, b] = choices
        after = forced(edges, modified)
        worse = sorted(k for k in after if after[k] > before.get(k, 0))
        gone = sorted(set(before) - set(after))
        result = dict(gone=gone, worse=worse)
        (directory / 'global.json').write_text(json.dumps(result))
        print('Site', site, 'removed', len(gone), 'new or worse', len(worse))


def gap(roads, links):
    """First point where following existing links without a lane change fails."""
    arriving = {j for _, j in links[roads[0], roads[1]]}
    for a, b in zip(roads[1:], roads[2:]):
        leaving = {i for i, _ in links[a, b]}
        if arriving.isdisjoint(leaving):
            return a, sorted(arriving), sorted(leaving)
        arriving = {j for i, j in links[a, b] if i in arriving}
    raise ValueError('No lane change needed')


def earlier(roads, old, old_links, parts):
    # Compare only a complete movement on aligned benchmark edges.
    names = [e.split('~')[0] for e in roads]
    if any(e not in old or not parts.get(e) for e in names):
        return 'unmatched road'
    chain = [e for i, e in enumerate(names) if i == 0 or e != names[i-1]]
    if len(chain) < 3:
        return 'no old interior road'
    if not all((a, b) in old_links for a, b in zip(chain, chain[1:])):
        return 'no matching car path'
    if any(old[e][3] >= shortlanes.SHORT for e in chain[1:-1]):
        return 'long interior road'
    if min(old[chain[0]][3], old[chain[-1]][3]) < shortlanes.SHORT:
        return 'short boundary'
    return 'old gap' if shortlanes.changes_needed(old_links, chain) else 'continuous'


def original_name(edge, parts):
    """Undo working_v2/stable_ids.new_names on a finished edge."""
    base, sep, number = edge.partition('~')
    if not parts.get(base):
        return edge.removesuffix('+new')
    return parts[base][int(number) if sep else 0]


def way(edge):
    return edge.split('#')[0]


def split_node(edge, parts, edges, old_nodes):
    """Is there a continuing piece of this way across the new endpoint?"""
    base = edge.split('~')[0]
    for k, name in enumerate(parts[base]):
        other = base if k == 0 else f'{base}~{k}'
        if other == edge or way(name) != way(original_name(edge, parts)):
            continue
        for a, b in [(edge, other), (other, edge)]:
            node = edges[a][1]
            if node == edges[b][0] and node not in old_nodes:
                return node
    return None


def causes(roads, edges, old, parts, old_nodes, links):
    cut, nodes, narrow, ramp, ambiguous = [], [], [], [], []
    raw = [original_name(e, parts) for e in roads]
    for e, name in zip(roads[1:-1], raw[1:-1]):
        base = e.split('~')[0]
        if (base in old and len(parts.get(base, [])) > 1 and old[base][3] >= shortlanes.SHORT
                and set(edges[e][:2]) - old_nodes):
            node = split_node(e, parts, edges, old_nodes)
            if node is None:
                ambiguous.append(e)
            else:
                cut.append(e)
                nodes.append(node)
        if 'AddedOnRampEdge' in name or 'AddedOffRampEdge' in name:
            ramp.append(e)
    for a, b, u, v in zip(roads, roads[1:], raw, raw[1:]):
        if way(u) == way(v) and edges[a][2] > edges[b][2]:
            narrow.append(a + '>' + b)
    where, arriving, leaving = gap(roads, links)
    if ramp:
        cause = 'converter ramp'
    elif cut:
        cause = 'new junction'
    elif narrow:
        cause = 'possible narrowing'
    else:
        cause = 'lane choice or tags unresolved'
    return dict(hypothesis=cause, status='ASSUMED', lane_tags='unknown', physical_width='unknown',
                first_gap=where, reachable=' '.join(map(str, arriving)), required=' '.join(map(str, leaving)),
                split=' '.join(cut), split_node=' '.join(nodes), uncertain_split=' '.join(ambiguous),
                drop=' '.join(narrow), ramp=' '.join(ramp), before_rename=' '.join(raw),
                lane_counts=' '.join(str(edges[e][2]) for e in roads),
                links=' | '.join(' '.join(f'{i}>{j}' for i, j in links[a, b])
                                 for a, b in zip(roads, roads[1:])))


def table(path, rows):
    with open(path, 'w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def classify(folder, bench, work, out):
    rows = rank(folder)
    sites = group(rows)
    gate = next(g['value'] for g in json.loads((folder / 'gates.json').read_text())
                if 'forced lane change' in g['gate'])
    if Counter(r['roads'] for r in rows) != Counter(' '.join(r['roads']) for r in gate['all']):
        raise ValueError('Gate and CSV disagree')
    tags = set()
    old, old_links, _ = index(bench, tags)
    old_nodes = {j for e in old.values() for j in e[:2]}
    parts = json.loads((folder / 'old_to_new.json').read_text())
    edges, links, _ = index(folder / 'working.net.xml.gz', tags)
    print('Road and lane parameters or turn and lanes fields', sorted(tags))
    before = forced(edges, links)
    benchmark = forced(old, old_links)
    if len(benchmark) != gate['benchmark has'] or len(rows) != gate['new']:
        raise ValueError('Gate counts disagree')
    print('Forced totals, benchmark', len(benchmark), 'v24', len(before))
    records = []
    for r in rows:
        roads = r['roads'].split()
        info = causes(roads, edges, old, parts, old_nodes, links)
        records.append(dict(rank=r['rank'], site=r['site'], cars=r['cars'], roads=r['roads'],
                            lat=r['lat'], lon=r['lon'], metres=r['metres of short road'],
                            changes=before[r['roads']], benchmark=earlier(roads, old, old_links, parts),
                            **info))
    print(Counter(r['hypothesis'] for r in records))
    out.mkdir(exist_ok=True)
    table(out / 'movements.csv', records)
    print('First 30 matches', sum(r['cars'] for r in records[:30]),
          'sites', len(sites), 'with demand', sum(group[0]['cars'] > 0 for group in sites))
    table(out / 'sites.csv', [dict(site=group[0]['site'], car_movements=sum(r['cars'] for r in group),
                                  ranks=' '.join(str(r['rank']) for r in group),
                                  busiest=group[0]['roads']) for group in sites])
    global_check(work, edges, links, before)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('folder', 'bench', 'work', 'out'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    classify(args.folder, args.bench, args.work, args.out)
