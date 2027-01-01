"""Independent numeric proof for kept outer pieces and short-road stop lines."""
import gzip
import json
import xml.etree.ElementTree as ET
from shapely.geometry import LineString,Point
from shapely.ops import substring
from common import HERE,points,save
from local_redraw import WORK


def main():
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:area=json.load(f)
    source=ET.parse(WORK/'before.net.xml').getroot();old={e.get('id'):e for e in source.findall('edge') if not e.get('function')};rows=[]
    for case in ('control','two','flare'):
        root=ET.parse(WORK/f'{case}.net.xml').getroot();new={e.get('id'):e for e in root.findall('edge') if not e.get('function')}
        for r in area['splits']:
            for before,after in zip(old[r['edge']].findall('lane'),new[r['edge']].findall('lane')):
                original=LineString(points(before.get('shape')));result=LineString(points(after.get('shape')));cut=original.project(Point(r['point']))
                expected=substring(original,0,cut) if r['incoming'] else substring(original,cut,original.length)
                error=result.hausdorff_distance(expected);length=float(before.get('length'))*expected.length/original.length
                rows.append(dict(case=case,lane=after.get('id'),geometry_error_m=error,stored_length_error_m=abs(float(after.get('length'))-length),kind='kept outer piece'))
        for r in area['short_boundaries']:
            for before,after in zip(old[r['edge']].findall('lane'),new[r['edge']].findall('lane')):
                i=0 if r['incoming'] else -1;a=points(before.get('shape'))[i];b=points(after.get('shape'))[i]
                rows.append(dict(case=case,lane=after.get('id'),geometry_error_m=((a[0]-b[0])**2+(a[1]-b[1])**2)**.5,stored_length_error_m=0,kind='kept outer stop line'))
    passed=all(r['geometry_error_m']<.0001 and r['stored_length_error_m']<.000001 for r in rows)
    save(HERE/'evidence/local_boundary_proof.json',dict(status='VERIFIED source-polyline/stop-line comparison',passed=passed,rows=rows))
    if not passed:raise RuntimeError('Outer boundary changed')
    print('VERIFIED kept outer geometry and stop lines:',len(rows),'lane checks',flush=True)


if __name__=='__main__':main()
