"""Check numeric origins and destinations against the actual split components."""
import gzip
import json
import xml.etree.ElementTree as ET
from common import HERE,save
from local_redraw import WORK


def audit():
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:area=json.load(f)
    splits={r['edge']:r for r in area['splits']}
    roads={e.get('id'):e for e in ET.parse(WORK/'control.net.xml').getroot().findall('edge') if not e.get('function')}
    positions=[]
    for demand in ('D_s42','N_s42'):
        converted={v.get('id'):v for v in ET.parse(WORK/f'{demand}.control.rou.xml').getroot().findall('vehicle')}
        for v in ET.parse(WORK/f'{demand}.rou.xml').getroot().findall('vehicle'):
            line=v.find('route').get('edges').split();cv=converted[v.get('id')];new=cv.find('route').get('edges').split()
            for field,edge,start in [('departPos',line[0],True),('arrivalPos',line[-1],False)]:
                value=v.get(field,'')
                if edge not in splits or not value.replace('.','',1).isdigit():continue
                split=splits[edge];left=edge if split['incoming'] else split['inner'];right=split['inner'] if split['incoming'] else edge
                span=float(roads[left].find('lane').get('length'));actual=float(cv.get(field));component=new[0] if start else new[-1];offset=span if component==right else 0
                if abs(actual+offset-float(value))>=1e-5:raise RuntimeError('Numeric split position changed: '+v.get('id')+' '+field)
                positions.append(dict(demand=demand,vehicle=v.get('id'),field=field,original=float(value),first_piece_length=span,actual=actual,offset=offset,component=component))
    result=dict(status='VERIFIED corrected numeric origin/destination mapping',count=len(positions),rows=positions)
    save(HERE/'evidence/local_positions.json',result)
    print('VERIFIED numeric positions:',len(positions),flush=True)
    return result


if __name__=='__main__':audit()
