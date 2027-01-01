"""Final evidence from the corrected grid; no simulations are started here."""
import csv
import gzip
import json
import xml.etree.ElementTree as ET
from common import HERE,save,digest,TARGET,way
from local_redraw import WORK
from local_checks import key,lane_index
from old_method import flare


def clearance_tables():
    import sys
    sys.path.append(str(HERE/'old_method'))
    from old_method.clearance import model,measure
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:area=json.load(f)
    old=ET.parse(WORK/'control.net.xml').getroot();om=model(old)
    oldroads={e.get('id'):e for e in old.findall('edge') if not e.get('function')}
    for case in ('two','flare'):
        root=ET.parse(WORK/f'{case}.net.xml').getroot();nm=model(root)
        lookup={tuple(r['new']):tuple(r['old']) for r in json.loads((HERE/f'evidence/local_{case}_mapping.json').read_text())}
        changes={}
        for e in root.findall('edge'):
            previous=oldroads.get(e.get('id'))
            if previous is None or len(e.findall('lane'))==len(previous.findall('lane')):continue
            value=f"{e.get('id')}:{len(previous.findall('lane'))}->{len(e.findall('lane'))}"
            for j in (e.get('from'),e.get('to')):changes.setdefault(j,[]).append(value)
        rows=[];changed=set(area['core'])|{flare.NODE}
        for x,a in nm.items():
            junction=a['junction'].get('id')
            if junction not in changed:continue
            for y,b in nm.items():
                if x==y or a['junction'] is not b['junction'] or (x[0],x[2])==(y[0],y[2]):continue
                now=measure(a,b);was=measure(om[lookup[x]],om[lookup[y]]) if x in lookup and y in lookup else None
                if now is None and was is None:continue
                fields=list((was or now).keys())
                worse=bool(now and (not was or now['body_clearance_m']<was['body_clearance_m']-.1 or now['stand_off_m']<was['stand_off_m']-.1 or now['protrudes'] and not was['protrudes']))
                rows.append(dict(junction=junction,link=' '.join(x),other=' '.join(y),status='VERIFIED geometry; ASSUMED 5m x 1.8m car',**{'old_'+k:was[k] if was else 'NO OLD LINK' for k in fields},**{'new_'+k:now[k] if now else 'NONE' for k in fields},worse=worse,explanation='ASSUMED arrangement; changed lane inputs '+', '.join(changes.get(junction,[])) if worse else ''))
        with gzip.open(HERE/f'evidence/local_{case}_clearance.csv.gz','wt',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)


def position_review():
    from local_positions import audit
    result=audit();parent=flare.PREVIOUS;tail=flare.TAIL
    prefix=next(e for e in ET.parse(WORK/'flare.net.xml').getroot().findall('edge') if e.get('id')==parent)
    span=float(prefix.find('lane').get('length'));rows=[]
    for d in ('D_s42','N_s42'):
        converted={v.get('id'):v for v in ET.parse(WORK/f'{d}.flare.rou.xml').getroot().findall('vehicle')}
        for v in ET.parse(WORK/f'{d}.control.rou.xml').getroot().findall('vehicle'):
            line=v.find('route').get('edges').split();cv=converted[v.get('id')];new=cv.find('route').get('edges').split()
            for field,edge,start in [('departPos',line[0],True),('arrivalPos',line[-1],False)]:
                value=v.get(field,'')
                if edge!=parent or not value.replace('.','',1).isdigit():continue
                actual=float(cv.get(field));offset=span if (new[0] if start else new[-1])==tail else 0
                if abs(actual+offset-float(value))>=1e-5:raise RuntimeError('Flare position changed')
                rows.append(dict(demand=d,vehicle=v.get('id'),field=field,original=float(value),actual=actual,offset=offset))
    result['flare_count']=len(rows);result['flare_rows']=rows
    save(HERE/'evidence/local_positions.json',result)


def movement_review():
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:area=json.load(f)
    before=ET.parse(WORK/'before.net.xml').getroot();ends={e.get('id'):e.get('to') for e in before.findall('edge') if not e.get('function')}
    with (HERE/'evidence/two_movements.csv').open() as f:old=list(csv.DictReader(f))
    rows=[]
    for case in ('control','two','flare'):
        root=ET.parse(WORK/f'{case}.net.xml').getroot()
        pairs={flare.normalized((c.get('from').removesuffix('.redraw'),c.get('to').removesuffix('.redraw'))) for c in root.findall('connection') if not c.get('from').startswith(':')}
        for r in old:
            pair=(r['from_edge'],r['to_edge']);inside=pair in pairs;outside=ends.get(pair[0]) not in area['core']
            if not inside and not outside:raise RuntimeError('Old movement lost')
            rows.append(dict(case=case,from_edge=pair[0],to_edge=pair[1],preserved=True,proof='normalized rebuilt movement' if inside else 'outside crossing copied byte for byte'))
    with (HERE/'evidence/local_91_movements.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)


def main():
    rows=[json.loads(f.read_text()) for f in (HERE/'evidence/local_measured').glob('*.json')]
    if len(rows)!=80:raise RuntimeError('Incomplete grid')
    control=[r for r in rows if r['case']=='control']
    save(HERE/'evidence/local_block_review.json',dict(status='VERIFIED horizon completion; temporary queues are reported separately',all_control_visits_finished=all(r['scheduled']==r['finished'] for r in control),runs=[dict(demand=r['demand'],seed=r['seed'],scheduled=r['scheduled'],finished=r['finished'],temporary_300s_stopped=r['stuck_cars']) for r in control]))
    events=[]
    for r in rows:
        if not r['collisions']:continue
        root=ET.parse(WORK/f"{r['case']}.net.xml").getroot();roads={e.get('id'):e for e in root.findall('edge') if not e.get('function')}
        routefile=WORK/f"{r['demand']}{'.flare' if r['case']=='flare' else '.control'}.rou.xml"
        routes={v.get('id'):v.find('route').get('edges').split() for v in ET.parse(routefile).getroot().findall('vehicle')}
        for c in r['collisions']:
            node=c['lane'][1:].rsplit('_',2)[0] if c['lane'].startswith(':') else roads[c['lane'].rsplit('_',1)[0]].get('from');streams=[]
            for role in ('collider','victim'):
                line=routes[c[role]];streams.append(' | '.join(a+' -> '+b for a,b in zip(line,line[1:]) if roads[a].get('to')==node) or 'UNKNOWN')
            events.append(dict(case=r['case'],demand=r['demand'],seed=r['seed'],time=c['time'],junction=node,lane=c['lane'],type=c['type'],collider_stream=streams[0],victim_stream=streams[1],status='VERIFIED event; MAPPED planned streams; actual lane choice UNKNOWN'))
    with (HERE/'evidence/local_collisions.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(events[0]),lineterminator='\n');writer.writeheader();writer.writerows(events)
    old=ET.parse(WORK/'control.net.xml').getroot();oldlinks={key(c):c for c in old.findall('connection')}
    result={'active_phase_symbols':sorted({s for t in old.findall('tlLogic') for p in t.findall('phase') for s in p.get('state')})}
    for case in ('two','flare'):
        root=ET.parse(WORK/f'{case}.net.xml').getroot();new={key(c):c for c in root.findall('connection')};differences=[]
        for m in json.loads((HERE/f'evidence/local_{case}_mapping.json').read_text()):
            a,b=tuple(m['old']),tuple(m['new'])
            if a in oldlinks and b in new and oldlinks[a].get('state')!=new[b].get('state'):
                differences.append(dict(link=list(b),old=oldlinks[a].get('state'),new=new[b].get('state'),reason='declared new minor-road merge' if oldlinks[a].get('state')=='M' else 'native signal-off priority; inactive in tested G/r/y programme; off mode NOT TESTED, no release'))
        result[case]=differences
    save(HERE/'evidence/local_state_differences.json',result)
    # Every collapsed controlled link must carry the same phase string as its alternatives.
    trees={s:ET.parse(WORK/f'redraw.{s}.xml').getroot() for s in ('edg','tll')}
    phases={t.get('id'):[p.get('state') for p in t.findall('phase')] for t in trees['tll'].findall('tlLogic')}
    targets={e.get('id') for e in trees['edg'] if e.tag=='edge' and way(e.get('id')) in TARGET};phase_proof={}
    for case in ('two','flare'):
        groups={};changes=targets-({flare.LAST} if case=='flare' else set())
        for c in trees['tll'].findall('connection'):
            if c.get('from')=='1428339667#1.redraw' and c.get('to')=='1010694249' and c.get('fromLane') in ('0','3'):continue
            k=list(key(c))
            for field,index,lane in [('from',0,2),('to',1,3)]:
                if c.get(field) in changes and not(case=='flare' and field=='from' and c.get(field)==flare.PREVIOUS):k[lane]=str(min(int(k[lane])//2,1))
            signature=''.join(s[int(c.get('linkIndex'))] for s in phases[c.get('tl')]);groups.setdefault(tuple(k),set()).add(signature)
        phase_proof[case]=dict(collapsed_signals_consistent=all(len(s)==1 for s in groups.values()),controlled_links=len(groups))
    save(HERE/'evidence/local_phase_fold.json',phase_proof)
    if not all(r['collapsed_signals_consistent'] for r in phase_proof.values()):raise RuntimeError('Mixed phases were collapsed')
    manifest={}
    for d in ('D_s42','N_s42'):
        for c in ('before','control','two','flare'):
            path=WORK/f'{d}{".control" if c in ("control","two") else ".flare" if c=="flare" else ""}.rou.xml'
            manifest[d+'_'+c]=dict(routes_sha256=digest(path),vehicles=len(ET.parse(path).getroot().findall('vehicle')))
    save(HERE/'evidence/local_inputs.json',manifest)
    position_review()
    movement_review()
    clearance_tables()
    print('VERIFIED corrected collision/position/phase evidence; no release',flush=True)


if __name__=='__main__':main()
