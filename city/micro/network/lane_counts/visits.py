"""Keep every learned planned visit; use recorded boundary times when known."""
import collections
import copy
import json
import xml.etree.ElementTree as ET
import flare
from common import DATA,HERE,digest,save
from patch import edges,movements

WORK=HERE/'work'


def segments(route,selected,allowed=None):
    start=None
    for k,e in enumerate(route+['']):
        disconnected = (start is not None and k>0 and e in selected and allowed is not None
                        and (route[k-1],e) not in allowed)
        if disconnected:
            yield start,k
            start=k
        elif e in selected and start is None:
            start=k
        elif e not in selected and start is not None:
            yield start,k
            start=None


def vehicles(path):
    context=ET.iterparse(path,events=('start','end'))
    _,root=next(context)
    for event,e in context:
        if event=='end' and e.tag=='vehicle':
            yield e
            root.clear()


def make(run_name):
    folder=DATA/'learned'/run_name/'day_016'
    info=json.loads((HERE/'evidence/cutout.json').read_text())
    selected=set(info['edges'])
    network=ET.parse(WORK/'before.net.xml').getroot()
    road=edges(network)
    allowed=movements(network)
    free={i:float(e.find('lane').get('length'))/float(e.find('lane').get('speed')) for i,e in road.items()}
    observed={}
    observed_routes={}
    for v in vehicles(folder/'vehroute.xml'):
        route=v.find('route')
        if route is None:
            route=v.find('routeDistribution/route')
        if route is None:
            continue
        line=route.get('edges','').split()
        exits=route.get('exitTimes','').split()
        if not any(e in selected for e in line):
            continue
        observed_routes[v.get('id')]=line
        for a,b in segments(line,selected,allowed):
            entry=float(v.get('depart','-1')) if a==0 else float(exits[a-1]) if a-1<len(exits) else -1
            finished=b-1<len(exits) and float(exits[b-1])>=0
            if entry>=0:
                observed[v.get('id'),a]=(entry,finished)
    # Outside free-driving times are file facts, not measured boundary entry times.
    from common import attrs,blocks
    all_free={}
    for tag,text in blocks(DATA/'v25p/working.net.xml.gz'):
        if tag=='edge' and 'function' not in attrs(text):
            lane=next(l for l in text.splitlines() if l.strip().startswith('<lane '))
            a=attrs(lane.strip());all_free[attrs(text)['id']]=float(a['length'])/float(a['speed'])
    out=[];counts=collections.Counter();source_trips=0
    expected_occurrences=collections.Counter()
    for v in vehicles(folder/'routes.rou.xml'):
        source_trips+=1
        route=v.find('route')
        if route is None:
            raise ValueError('Route references are not supported')
        line=route.get('edges').split()
        if not any(i in selected for i in line):
            continue
        expected_occurrences.update(i for i in line if i in selected)
        mismatch=v.get('id') in observed_routes and observed_routes[v.get('id')]!=line
        if mismatch:
            counts['observed_route_mismatch']+=1
        elapsed=0.0
        cumulative=[]
        for i in line:
            cumulative.append(elapsed)
            if i not in all_free:
                raise ValueError('Unknown route edge '+i)
            elapsed+=all_free[i]
        for number,(a,b) in enumerate(segments(line,selected,allowed)):
            counts['planned_visits']+=1
            if (v.get('id'),a) in observed and not mismatch:
                departure,finished=observed[v.get('id'),a]
                counts['recorded_boundary_time']+=1
                counts['recorded_visit_exit' if finished else 'no_recorded_visit_exit']+=1
                status='VERIFIED source upstream exit; ASSUMED boundary entry proxy'
            else:
                departure=float(v.get('depart'))+cumulative[a]
                counts['assumed_boundary_time']+=1
                status='ASSUMED scheduled departure + external-edge free-driving time; internal time omitted'
            attributes={k:value for k,value in v.attrib.items() if k in ('type','speedFactor','color')}
            attributes.update(id=v.get('id')+'.visit'+str(number),depart=f'{departure:.2f}',departLane='best')
            if a==0:
                for key in ('departPos','departSpeed'):
                    if key in v.attrib:
                        attributes[key]=v.get(key)
            else:
                attributes.update(departPos='base',departSpeed='0')
            if b==len(line) and 'arrivalPos' in v.attrib:
                attributes['arrivalPos']=v.get('arrivalPos')
            car=ET.Element('vehicle',attributes)
            ET.SubElement(car,'route',edges=' '.join(line[a:b]))
            out.append(car)
    actual_occurrences=collections.Counter(i for v in out for i in v.find('route').get('edges').split())
    if expected_occurrences != actual_occurrences:
        raise RuntimeError('Selected route edge occurrences were lost or duplicated')
    counts['selected_edge_occurrences']=sum(actual_occurrences.values())
    out.sort(key=lambda v:(float(v.get('depart')),v.get('id')))
    root=ET.Element('routes')
    root.extend(out)
    ET.ElementTree(root).write(WORK/f'{run_name}.rou.xml',encoding='utf-8',xml_declaration=True)
    # Same visits and departure times. Only split-edge names/positions change.
    changed=ET.Element('routes')
    split_length=136.15-flare.TAIL_LENGTH
    position_changes=0
    for car in out:
        v=copy.deepcopy(car)
        line=v.find('route').get('edges').split()
        expanded=[]
        for i in line:
            expanded.extend([i,flare.TAIL] if i==flare.PREVIOUS else [i])
        if line[0]==flare.PREVIOUS and v.get('departPos','').replace('.','',1).isdigit() and float(v.get('departPos'))>=split_length:
            expanded=expanded[1:]
            v.set('departPos',f'{float(v.get("departPos"))-split_length:.2f}');position_changes+=1
        if line[-1]==flare.PREVIOUS and v.get('arrivalPos','').replace('.','',1).isdigit():
            p=float(v.get('arrivalPos'))
            if p<=split_length:
                expanded=expanded[:-1]
            else:
                v.set('arrivalPos',f'{p-split_length:.2f}')
            position_changes+=1
        v.find('route').set('edges',' '.join(expanded))
        changed.append(v)
    ET.ElementTree(changed).write(WORK/f'{run_name}.flare.rou.xml',encoding='utf-8',xml_declaration=True)
    ledger=dict(status='VERIFIED file extraction; ASSUMED fallback explicitly counted',run=run_name,
                source_trips=source_trips,counts=dict(counts),retained_visits=len(out),dropped_visits=0,
                future_visits=sum(float(v.get('depart'))>=5399 for v in out),
                split_position_adjustments=position_changes,
                source_route_sha256=digest(folder/'routes.rou.xml'),source_observed_sha256=digest(folder/'vehroute.xml'),
                routes_sha256=digest(WORK/f'{run_name}.rou.xml'),flare_routes_sha256=digest(WORK/f'{run_name}.flare.rou.xml'),
                boundary='ASSUMED upstream exit time equals boundary entry (internal travel omitted); departLane best; clipped entries base position and speed 0; source origin settings retained; visits split at cut junctions',
                limitation='Outside queues and feedback absent. All planned visits kept, including never observed ones.')
    save(HERE/f'evidence/{run_name}_visits.json',ledger)
    print(json.dumps(ledger,ensure_ascii=False),flush=True)


if __name__=='__main__':
    import sys
    for name in sys.argv[1:] or ['D_s42','N_s42']:
        make(name)
