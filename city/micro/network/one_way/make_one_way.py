"""Remove reverse daytime ring edges without rebuilding: OLD NEW [--lanes keep|osm]."""
import argparse
import collections
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from common import PREFIXES, attrs, blocks, digest, replace, save, write_map


def prune(head, parts, removed, cut=False):
    """Delete movements and their inner paths; retain every other movement."""
    removed = set(removed)
    edges = {attrs(t)['id']: t for tag, t in parts if tag == 'edge'}
    missing = set(removed) - edges.keys()
    if missing:
        raise ValueError('unknown removed roads: ' + str(sorted(missing)))
    connections = [attrs(t) for tag, t in parts if tag == 'connection']
    inner_next = collections.defaultdict(list)
    for c in connections:
        if c['from'].startswith(':'):
            inner_next[c['from'] + '_' + c['fromLane']].append(c)

    def path(c):
        lanes, todo = set(), [c['via']] if 'via' in c else []
        while todo:
            lane = todo.pop()
            if lane in lanes:
                continue
            lanes.add(lane)
            for nxt in inner_next[lane]:
                if 'via' in nxt:
                    todo.append(nxt['via'])
        return lanes

    gone, kept = set(), set()
    removed_links, kept_links = collections.defaultdict(set), collections.defaultdict(set)
    for c in connections:
        if c['from'].startswith(':'):
            continue
        dead = c['from'] in removed or c['to'] in removed
        (gone if dead else kept).update(path(c))
        if 'tl' in c:
            (removed_links if dead else kept_links)[c['tl']].add(int(c['linkIndex']))
    gone -= kept
    gone.update(l.get('id') for e in removed for l in ET.fromstring(edges[e]).findall('lane'))
    dead_inner = set()
    for eid, text in edges.items():
        if not eid.startswith(':'):
            continue
        lanes = {l.get('id') for l in ET.fromstring(text).findall('lane')}
        if lanes & gone:
            if not lanes <= gone:
                raise ValueError('partial internal edge needs explicit lane remapping: ' + eid)
            dead_inner.add(eid)
    links = {}
    for light, nums in removed_links.items():
        gone_nums = nums - kept_links[light]
        all_nums = nums | kept_links[light]
        if all_nums != set(range(max(all_nums) + 1)):
            raise ValueError('non-contiguous light links')
        links[light] = {old: i for i, old in enumerate(sorted(all_nums - gone_nums))}

    def lane_lists(text):
        for field in ('incLanes', 'intLanes'):
            m = re.search(field + r'="([^"]*)"', text)
            if m:
                text = replace(text, field, ' '.join(l for l in m[1].split() if l not in gone))
        return text

    dead_edges = removed | dead_inner
    out, changes = [], collections.Counter()
    for tag, text in parts:
        a, new = attrs(text), text
        if tag == 'edge' and a['id'] in dead_edges:
            new = ''
        elif tag == 'connection':
            if a['from'] in dead_edges or a['to'] in removed or a.get('via') in gone:
                new = ''
            elif a.get('tl') in links:
                new = replace(text, 'linkIndex', links[a['tl']][int(a['linkIndex'])])
        elif tag == 'junction':
            if a['id'] in gone:
                new = ''
            else:
                lanes = a.get('intLanes', '').split()
                drop = {i for i, l in enumerate(lanes) if l in gone}
                new = lane_lists(text)
                rows = list(re.finditer(r'        <request [^\n]*\n', new))
                if drop and rows:
                    if len(rows) != len(lanes):
                        raise ValueError('request table size ' + a['id'])
                    table = []
                    for i, m in enumerate(rows):
                        r = attrs(m[0])
                        if int(r['index']) != i:
                            raise ValueError('request order')
                        if i in drop:
                            continue
                        row = replace(m[0], 'index', len(table))
                        for field in ('response', 'foes'):
                            if len(r[field]) != len(rows):
                                raise ValueError('request bit length')
                            bits = ''.join(b for j, b in enumerate(r[field][::-1]) if j not in drop)[::-1]
                            row = replace(row, field, bits)
                        table.append(row)
                    new = new[:rows[0].start()] + ''.join(table) + new[rows[-1].end():]
        elif tag == 'tlLogic' and a['id'] in links:
            keep = links[a['id']]
            def phase(m):
                state = attrs(m[0])['state']
                if len(state) != max(set(keep) | removed_links[a['id']]) + 1:
                    raise ValueError('phase/link count')
                return replace(m[0], 'state', ''.join(state[k] for k in sorted(keep)))
            new = re.sub(r'<phase [^\n]*', phase, text)
        elif tag == 'roundabout' and set(a.get('edges', '').split()) & set(removed):
            if not cut:
                raise ValueError('removed road in a roundabout record')
            left = [e for e in a['edges'].split() if e not in removed]
            if not left:
                new = ''
            else:
                new = replace(text, 'edges', ' '.join(left))
                nodes = {attrs(edges[e])[k] for e in left for k in ('from', 'to')}
                new = replace(new, 'nodes', ' '.join(n for n in a['nodes'].split() if n in nodes))
        if new != text:
            changes[tag] += 1
        if new:
            out.append((tag, new))
    return out, dict(changes)


def make(old, new, lanes='keep'):
    if Path(old).resolve() == Path(new).resolve():
        raise ValueError('source must stay read only')
    if lanes == 'osm':
        raise ValueError('osm requires new lane shapes, lane-to-lane turns, inner paths, conflict rows/columns and light links; copying opposite lanes would reverse their geometry and cannot supply safe crossing paths. No safe deletion-only patch is defined.')
    head, parts = blocks(old)
    removed = {attrs(t)['id'] for tag, t in parts if tag == 'edge' and attrs(t)['id'].startswith(PREFIXES)}
    if not removed:
        raise ValueError('no reverse ring roads found')
    out, changes = prune(head, parts, removed)
    before = {attrs(t)['id']: t for tag, t in parts if tag == 'edge' and 'from' in attrs(t)}
    after = {attrs(t)['id']: t for tag, t in out if tag == 'edge' and 'from' in attrs(t)}
    assert set(before) - after.keys() == removed
    assert all(before[k] == t for k, t in after.items())
    write_map(new, head, out)
    record = dict(status='VERIFIED SOFTWARE TEST', lanes=lanes, removed=sorted(removed),
                  unchanged_external_roads=len(after), changes=changes,
                  source_sha256=digest(old), result_sha256=digest(new))
    save(str(new) + '.proof.json', record)
    return record


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('old'); p.add_argument('new')
    p.add_argument('--lanes', choices=('keep', 'osm'), default='keep')
    a = p.parse_args()
    print(make(a.old, a.new, a.lanes))
