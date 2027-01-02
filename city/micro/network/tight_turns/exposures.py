"""Find every internal waiting body that can intrude into a main-road through lane."""
import collections
import csv
import gzip
import json
import math
import xml.etree.ElementTree as ET

from shapely.geometry import LineString

from inventory import HERE, MAIN, NET, Map, passenger, points, tangent, write_csv
from laboratory import external_connections, path_body, request_index, ribbon


def build():
    m = Map(ET.parse(gzip.open(NET)).getroot())
    with open(HERE/'inventory.csv') as f:
        inventory = {(r['from_edge'],r['to_edge'],r['from_lane'],r['to_lane']):r for r in csv.DictReader(f)}
    # The static route table is modelled demand, not a traffic count.
    from inventory import ROUTES, route_uses
    uses,_ = route_uses(ROUTES)
    by_node = collections.defaultdict(list)
    for c in m.connections:
        if not c.get('from').startswith(':'):
            by_node[m.edges[c.get('from')].get('to')].append(c)
    rows = []
    split_count = 0
    same_approach_count = 0
    for node,conns in by_node.items():
        throughs = [c for c in conns if c.get('dir') == 's'
                    and (m.edges[c.get('from')].get('type') in MAIN or m.edges[c.get('to')].get('type') in MAIN)
                    and passenger(m.lanes[c.get('from')+'_'+c.get('fromLane')])
                    and passenger(m.lanes[c.get('to')+'_'+c.get('toLane')])]
        if not throughs:
            continue
        for c in conns:
            if c.get('dir') == 't':
                continue
            names,path = m.path(c)
            if len(names) < 2 or not all(passenger(m.lanes[v]) for v in names+[c.get('from')+'_'+c.get('fromLane'),c.get('to')+'_'+c.get('toLane')]):
                continue
            split_count += 1
            first = m.lanes[names[0]]
            first_shape = points(first.get('shape'))
            arc = sum(math.dist(p,q) for p,q in zip(first_shape,first_shape[1:]))
            # SUMO's default front stop offset is 0.1 m before the lane end.
            distance = max(0,arc*(1-0.1/float(first.get('length'))))
            outline = path_body(m,c,distance)
            ti = request_index(m,node,c)
            req = m.junctions[node].findall('request')
            key = tuple(c.get(k) for k in ('from','to','fromLane','toLane'))
            screen = inventory.get(key,{})
            for through in throughs:
                if through is c:
                    continue
                if through.get('from') == c.get('from') and through.get('fromLane') == c.get('fromLane'):
                    same_approach_count += 1
                    continue
                lane_area = outline.intersection(ribbon(m,through)).area
                if lane_area < 1e-6:
                    continue
                si = request_index(m,node,through)
                names_s,shape_s = m.path(through)
                shape_s = points(m.lanes[through.get('from')+'_'+through.get('fromLane')].get('shape'))+shape_s+points(m.lanes[through.get('to')+'_'+through.get('toLane')].get('shape'))
                body_sweep = LineString(shape_s).buffer(0.9,cap_style=2)
                area = outline.intersection(body_sweep).area
                rows.append(dict(junction=node,from_edge=c.get('from'),to_edge=c.get('to'),
                                 from_lane=c.get('fromLane'),to_lane=c.get('toLane'),
                                 edge_pair_uses=uses[(c.get('from'),c.get('to'))],
                                 through_from=through.get('from'),through_to=through.get('to'),
                                 through_from_lane=through.get('fromLane'),through_to_lane=through.get('toLane'),
                                 through_from_class=m.edges[through.get('from')].get('type','UNKNOWN'),
                                 through_to_class=m.edges[through.get('to')].get('type','UNKNOWN'),
                                 through_edge_pair_uses=uses[(through.get('from'),through.get('to'))],
                                 kind=screen.get('kind','ordinary_non_t'),
                                 direction=c.get('dir'),heading_deg=screen.get('heading_deg','below_150'),
                                 light=bool(c.get('tl')),waiting_path=names[0],
                                 wait_path_drawn_m=round(distance,4),
                                 intrusion_lane_area_m2=round(lane_area,6),
                                 overlap_1p8m_through_sweep_area_m2=round(area,6),
                                 through_foe_turn=req[si].get('foes')[-1-ti],
                                 turn_yields_through=req[ti].get('response')[-1-si],
                                 simulation_collision='UNKNOWN unless sampled; see results.csv',
                                 street_permission='UNKNOWN',geometry='MAPPED v25p',
                                 body='ASSUMED 5 m by 1.8 m; chord heading; stop 0.1 m before split',
                                 use_status='VERIFIED modelled edge pairs; lane use UNKNOWN'))
    rows.sort(key=lambda r:(-r['edge_pair_uses'],-r['through_edge_pair_uses'],r['junction'],r['from_edge'],r['to_edge']))
    write_csv(HERE/'main_street_exposures.csv',rows)
    summary = dict(status='SOFTWARE TEST; geometry screen only, not observed collisions',
                   checked_non_t_split_movements_at_main_through_nodes=split_count,
                   same_incoming_lane_pairs_excluded=same_approach_count,
                   lane_pair_exposures=len(rows),junctions=len({r['junction'] for r in rows}),
                   turn_lane_connections=len({(r['from_edge'],r['to_edge'],r['from_lane'],r['to_lane']) for r in rows}),
                   positive_body_sweep_exposures=sum(r['overlap_1p8m_through_sweep_area_m2']>0 for r in rows),
                   kinds=dict(collections.Counter(r['kind'] for r in rows)))
    (HERE/'exposure_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__ == '__main__':
    build()
