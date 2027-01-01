"""Candidate gates against the admitted redraw, with lane-count explanations."""
import collections
import csv
import gzip
import json
import sys
import xml.etree.ElementTree as ET
from common import HERE,BIN,run,save,digest
from local_redraw import WORK,SOURCE
from local_checks import key,close_boundary,geometry_gaps,structure,memory,splice,outside_digest,preserve_outer,travel
from yielding import indexed,compare
from old_method import flare
sys.path.append(str(HERE/'old_method'))
from old_method.clearance import model,measure


def check(case):
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:area=json.load(f)
    old=ET.parse(WORK/'control.net.xml').getroot();root=ET.parse(WORK/f'{case}.drawn.xml').getroot()
    before=ET.parse(WORK/'before.net.xml').getroot();oldroads={e.get('id'):e for e in before.findall('edge') if not e.get('function')}
    for s in area['splits']:
        e=next(e for e in root.findall('edge') if e.get('id')==s['edge']);i=list(root).index(e);root.remove(e);root.insert(i,preserve_outer(oldroads[s['edge']],s))
    close_boundary(root,area,oldroads)
    mapping=json.loads((HERE/f'evidence/local_{case}_mapping.json').read_text())
    a,b=indexed(old),indexed(root);lookup={tuple(m['new']):tuple(m['old']) for m in mapping}
    links={key(c):c for c in root.findall('connection')}
    declared=[(('-1000000043572','1010694249~10','0','0'),('-1000000043573','1010694249~10','0','0')),
              (('443496061#4~16.redraw','1428339672#1','0','0'),('-198680844#5~4.redraw','1428339672#1','0','0'))]
    def resolve(k):
        for e in (k[0],k[0].removesuffix('.redraw'),k[0].removesuffix('.redraw')+'.redraw'):
            if (e,*k[1:]) in b:return (e,*k[1:])
        raise KeyError(k)
    declared=[(resolve(w),resolve(l)) for w,l in declared]
    exceptional={frozenset((w,l)) for w,l in declared}
    merge_rules=[]
    for winner,loser in declared:
        j,i=b[loser];other,n=b[winner]
        merge_rules.append(dict(winner=list(winner),loser=list(loser),loser_waits=j.findall('request')[i].get('response')[-1-n]=='1',winner_waits=other.findall('request')[n].get('response')[-1-i]=='1',loser_state=links[loser].get('state')))
    # Restore only pre-existing pair relationships; the two new rules stay converter-owned.
    for x,(j,i) in b.items():
        if x not in lookup:continue
        oj,oi=a[lookup[x]]
        for field in ('response','foes'):
            bits=list(j.findall('request')[i].get(field))
            for y,(other,n) in b.items():
                if other is not j or y not in lookup or frozenset((x,y)) in exceptional:continue
                ok,on=a[lookup[y]];bits[-1-n]=oj.findall('request')[oi].get(field)[-1-on]
            j.findall('request')[i].set(field,''.join(bits))
    yielding=compare(old,root,mapping)
    unexpected=[d for d in yielding['differences'] if frozenset((tuple(d['link']),tuple(d['other']))) not in exceptional]
    oldlinks={key(c):c for c in old.findall('connection')}
    times=[];light_errors=[]
    for k,original in lookup.items():
        if original not in oldlinks:continue
        oc,nc=oldlinks[original],links[k];t,u=travel(old,oc),travel(root,nc)
        times.append(dict(link=list(k),old=t,new=u,passes=abs(u-t)<=max(.02*t,.3)))
        if (oc.get('tl'),oc.get('linkIndex'))!=(nc.get('tl'),nc.get('linkIndex')):light_errors.append(list(k))
    def norm(pair):return flare.normalized(tuple(e.removesuffix('.redraw') for e in pair))
    oldmoves={norm((c.get('from'),c.get('to'))) for c in old.findall('connection') if not c.get('from').startswith(':')};oldmoves.discard(None);oldmoves={p for p in oldmoves if p[0]!=p[1]}
    newmoves={norm((c.get('from'),c.get('to'))) for c in root.findall('connection') if not c.get('from').startswith(':')};newmoves.discard(None);newmoves={p for p in newmoves if p[0]!=p[1]}
    gaps=geometry_gaps(root);errors=structure(root)
    # Record every clearance regression; identify the lane-count-only input changes.
    om,nm=model(old),model(root);rows=[]
    for x,p in nm.items():
        if x not in lookup:continue
        for y,q in nm.items():
            if x==y or p['junction'] is not q['junction'] or (x[0],x[2])==(y[0],y[2]) or y not in lookup:continue
            now=measure(p,q);was=measure(om[lookup[x]],om[lookup[y]])
            if now is None and was is None:continue
            worse=bool(now and (not was or now['body_clearance_m']<was['body_clearance_m']-.1 or now['stand_off_m']<was['stand_off_m']-.1 or now['protrudes'] and not was['protrudes']))
            rows.append(dict(link=' '.join(x),other=' '.join(y),old=json.dumps(was),new=json.dumps(now),worse=worse,explanation='ASSUMED lane arrangement: four-to-two lane inputs and selected central lane shapes change this junction geometry; no speed/driver/demand change' if worse else ''))
    with gzip.open(HERE/f'evidence/local_{case}_clearance.csv.gz','wt',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    ET.ElementTree(root).write(WORK/f'{case}.net.xml',encoding='utf-8',xml_declaration=True)
    warnings={}
    for name in ('control',case):
        memory();result=run([BIN/'sumo','-n',f'{name}.net.xml','--end','0','--no-step-log','true'],WORK)
        warnings[name]=collections.Counter(l for l in (result.stdout+result.stderr).splitlines() if 'Warning:' in l or 'Error:' in l)
    gates=dict(movements=oldmoves==newmoves,yielding=not unexpected,merge_priorities=all(m['loser_waits'] and not m['winner_waits'] for m in merge_rules),lane_ends=not gaps,structure=not errors,light_links=not light_errors,free_times=all(t['passes'] for t in times),load=not(warnings[case]-warnings['control']))
    report=dict(status='VERIFIED SOFTWARE TEST candidate static gates',case=case,gates=gates,admitted=all(gates.values()),merge_rules=merge_rules,unexpected_yielding=unexpected,gaps=gaps,errors=errors,light_errors=light_errors,time_failures=[t for t in times if not t['passes']],warnings={k:dict(v) for k,v in warnings.items()},clearance_pairs=len(rows),clearance_regressions=sum(r['worse'] for r in rows),candidate_sha256=digest(WORK/f'{case}.net.xml'))
    save(HERE/f'evidence/local_{case}_checks.json',report)
    print(case,gates,flush=True)
    return report


if __name__=='__main__':
    for case in ('two','flare'):check(case)
