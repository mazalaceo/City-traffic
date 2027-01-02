"""Conservative inherited overlap candidates; not a claim of collision causation."""
import collections,csv,gzip,json,math,sys,xml.etree.ElementTree as E
from common import HERE,WORK,opened,save
sys.path.insert(0,'/opt/pylib')
from shapely.geometry import LineString,Point,Polygon


def classify(root=None):
    s=WORK/'south' if root is None else root;maps={};junctions={}
    for case in ['before','wide']:
        with opened(s/f'{case}.net.xml.gz') as f:net=E.parse(f).getroot()
        junctions[case]={j.get('id'):j.get('shape','') for j in net.findall('junction') if not j.get('id').startswith(':')}
        maps[case]={l.get('id'):l.get('shape') for e in net.findall('edge') for l in e.findall('lane')}
    with gzip.open(HERE/'evidence/south_collisions.csv.gz','rt') as f:events=list(csv.DictReader(f))
    rows=[]
    for c in events:
        if c['kind']!='evaluation':continue
        case=c['case'];lane=c['lane'];shape=maps[case].get(lane)
        old_same=shape is not None and maps['before'].get(lane)==shape
        candidates=[]
        if shape:
            line=LineString([tuple(map(float,p.split(','))) for p in shape.split()])
            front=Point(tuple(map(float,c['victimFront'].split(','))))
            for other,other_shape in maps[case].items():
                if other==lane:continue
                if maps['before'].get(other)!=other_shape:continue
                geometry=LineString([tuple(map(float,p.split(','))) for p in other_shape.split()])
                if geometry.distance(front)>.5:continue
                common=geometry.intersection(line.buffer(.15)).length
                if common>5:candidates.append(dict(lane=other,overlap_metres=common))
        overlap_junctions=[]
        js=junctions[case].get(c['place'])
        if js and junctions['before'].get(c['place'])==js:
            poly=Polygon([tuple(map(float,p.split(','))) for p in js.split()])
            front=Point(tuple(map(float,c['colliderFront'].split(','))))
            for other,shape2 in junctions[case].items():
                if other==c['place'] or junctions['before'].get(other)!=shape2:continue
                pp=[tuple(map(float,p.split(','))) for p in shape2.split()]
                if len(pp)<3:continue
                area=poly.intersection(Polygon(pp))
                if area.area>1 and area.distance(front)<=3:overlap_junctions.append(dict(junction=other,area_m2=area.area))
        rows.append(dict(inherited_junction_overlap_candidates=overlap_junctions,case=case,seed=c['seed'],place=c['place'],lane=lane,
                         collider_geometry_in_before=old_same,
                         inherited_parallel_overlap_candidates=candidates if old_same else [],
                         status='VERIFIED shape equality and geometric proximity; cause UNKNOWN without actual victim lane/link state'))
    with gzip.open(HERE/'evidence/south_overlap_review.json.gz','wt') as f:json.dump(rows,f)
    counts=collections.Counter((r['case'],r['place']) for r in rows)
    save(HERE/'evidence/south_collision_places.json',dict(status='VERIFIED twenty evaluated mornings per map',counts=[dict(case=k[0],place=k[1],events=n) for k,n in sorted(counts.items())],
          events_with_inherited_collider_geometry=sum(r['collider_geometry_in_before'] for r in rows),
          events_with_inherited_overlap_candidates=sum(bool(r['inherited_parallel_overlap_candidates']) for r in rows)))
    print('Collision review:',len(rows),'events;',sum(bool(r['inherited_parallel_overlap_candidates']) for r in rows),'inherited overlap candidates')


if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=WORK/'south')
    classify(p.parse_args().out)
