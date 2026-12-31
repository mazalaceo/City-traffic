"""Count planned cars on complete gate movements."""
import csv
from collections import Counter, defaultdict
import xml.etree.ElementTree as ET


def vehicles(path):
    parser = ET.iterparse(path, events=('start', 'end'))
    _, root = next(parser)
    for event, el in parser:
        if event == 'end' and el.tag == 'vehicle':
            yield el.attrib, el.find('route').get('edges').split()
            root.clear()


def matches(edges, starts):
    for i, edge in enumerate(edges):
        if edge in starts:
            for roads in starts[edge]:
                if edges[i:i + len(roads)] == list(roads):
                    yield roads


def rank(folder):
    with open(folder / 'forced_lane_changes.csv') as f:
        rows = list(csv.DictReader(f))
    starts = defaultdict(list)
    for row in rows:
        key = tuple(row['roads'].split())
        starts[key[0]].append(key)
    counts = Counter()
    hours = Counter()
    for attrs, edges in vehicles(folder / 'routes.rou.xml'):
        hours[int(float(attrs['depart']) // 3600)] += 1
        counts.update(set(matches(edges, starts)))
    if set(hours) != {0}:
        raise ValueError(hours)
    for row in rows:
        row['cars'] = counts[tuple(row['roads'].split())]
    print('Scheduled', hours[0], 'rows', len(rows), 'used', len(counts), 'car-movements', sum(counts.values()))
    return sorted(rows, key=lambda r: (-r['cars'], r['roads']))


def group(rows):
    """Merge rows sharing any interior edge, including indirect matches."""
    groups = []
    for n, row in enumerate(rows, 1):
        row['rank'] = n
        middle = set(row['roads'].split()[1:-1])
        members = [row]
        for short, others in groups.copy():
            if middle & short:
                groups.remove((short, others))
                middle.update(short)
                members.extend(others)
        groups.append((middle, members))
    sites = [sorted(m, key=lambda r: r['rank']) for _, m in groups]
    sites.sort(key=lambda m: (-sum(r['cars'] for r in m), m[0]['rank']))
    for site, members in enumerate(sites, 1):
        for row in members:
            row['site'] = site
    return sites
