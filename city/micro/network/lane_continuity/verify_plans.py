"""Cross-check ranks and cut-out demand directly against the source vehicles."""
import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path
import xml.etree.ElementTree as ET

from simulate import CHANGES, runfiles


def verify(folder, work, out):
    with open(out / 'movements.csv') as f:
        demand = {r['roads']: int(r['cars']) for r in csv.DictReader(f)}
    # Match on the first short road, independently of survey.matches.
    by_short = defaultdict(list)
    for key in demand:
        by_short[key.split()[1]].append(key)

    sites = defaultdict(set)
    turns, expected = {}, {}
    for site in CHANGES:
        directory = work / str(site)
        net = ET.parse(directory / 'before.net.xml')
        turns[site] = {(c.get('from'), c.get('to')) for c in net.findall('connection')}
        for edge in net.findall('edge'):
            if not edge.get('function'):
                sites[edge.get('id')].add(site)
        expected[site] = runfiles.routes(str(directory / 'cars.rou.xml'))

    ids, matched = set(), set()
    counts, visits, returns = Counter(), Counter(), Counter()
    for car in runfiles.rows(folder / 'routes.rou.xml', 'vehicle'):
        vid = car.get('id')
        if vid in ids or '.' in vid:
            raise ValueError('Duplicate source ID or ambiguous visit suffix', vid)
        ids.add(vid)
        roads = car.find('route').get('edges').split()
        hits, local = set(), defaultdict(list)
        for i, road in enumerate(roads):
            if i and road in by_short:
                for key in by_short[road]:
                    if roads[i-1:i+len(key.split())-1] == key.split():
                        hits.add(key)
            for site in sites.get(road, ()):
                # Split at any turn outside the copied junctions.
                if not i or (roads[i-1], road) not in turns[site]:
                    local[site].append([])
                local[site][-1].append(road)
        if hits:
            matched.add(vid)
        counts.update(hits)
        for site, pieces in local.items():
            for j, piece in enumerate(pieces):
                name = f'{vid}.{j}' if j else vid
                if expected[site].pop(name) != (float(car.get('depart')), piece):
                    raise ValueError('Visit mismatch', site, name)
                visits[site] += 1
                returns[site] += int(j > 0)
    if any(expected.values()) or counts != Counter(demand):
        raise ValueError('Additional local visits or route count mismatch')
    print('Source vehicles', len(ids), 'using listed movements', len(matched), 'matches', sum(counts.values()))
    print('Verified visits', sum(visits.values()), 'including return visits', sum(returns.values()))
    print('Visits in site order', *[visits[i] for i in CHANGES])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('folder', 'work', 'out'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    verify(args.folder, args.work, args.out)
