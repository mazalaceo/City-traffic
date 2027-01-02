"""Record what the supplied drawing can and cannot support at the named case."""
import gzip
import json
import xml.etree.ElementTree as ET

from shapely.geometry import LineString

from inventory import HERE, NET, points


def build():
    wanted = {'-1526720477~4','1000000016535#1','1526814849~1','1526814849~2'}
    roads = {}
    context = ET.iterparse(gzip.open(NET),events=('start','end'))
    _,root = next(context)
    for event,e in context:
        if event == 'end' and e.tag == 'edge':
            if e.get('id') in wanted:
                roads[e.get('id')] = dict(attributes=e.attrib,lanes=[l.attrib for l in e.findall('lane')])
            root.clear()
        if len(roads) == len(wanted):
            break
    service = LineString(points(roads['1000000016535#1']['attributes']['shape']))
    main = LineString(points(roads['-1526720477~4']['attributes']['shape']))
    crossing = service.intersection(main)
    info = dict(status='MAPPED OpenStreetMap-derived v25p edge and lane shapes; VERIFIED extraction',roads=roads,
                service_and_incoming_street_reference_shape_intersection=crossing.wkt,
                minimum_reference_shape_distance_m=service.distance(main),
                conclusion='UNKNOWN physical crossing/kerb position. Stored reference lines do not uniquely support moving a lane endpoint. No endpoint variant built.',
                scope='Lane clipping and offsetting can differ from mapped road reference lines. A reference line is not a kerb survey.')
    (HERE/'named_map_evidence.json').write_text(json.dumps(info,indent=2)+'\n')
    print(json.dumps({k:v for k,v in info.items() if k!='roads'},indent=2))


if __name__ == '__main__':
    build()
