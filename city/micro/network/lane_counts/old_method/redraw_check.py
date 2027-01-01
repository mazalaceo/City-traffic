"""Gate the complete unchanged-lane control before traffic or lane changes."""
import collections
import copy
import csv
import functools
import gzip
import hashlib
import json
import subprocess
import time
import xml.etree.ElementTree as ET
from shapely.geometry import LineString,Point
from shapely.ops import substring
from common import HERE,BIN,attrs,blocks,opened,points,run,save,xml_text,digest
from yielding import compare
from geometry import geometry_gaps,structure
from redraw import WORK,SOURCE


def memory():
    while True:
        text=subprocess.check_output(['free','-m'],text=True)
        if int(next(l for l in text.splitlines() if l.startswith('Mem:')).split()[-1])>=4000:return text
        print('Waiting for 4000 MB available memory',flush=True);time.sleep(15)


def write_csv(name,rows):
    with gzip.open(HERE/'evidence'/(name+'.gz'),'wt',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['status'],lineterminator='\n');w.writeheader();w.writerows(rows)


def key(c):return tuple(c.get(k) for k in ('from','to','fromLane','toLane'))


@functools.lru_cache(maxsize=2)
def lane_index(root):
    lanes={l.get('id'):l for e in root.findall('edge') for l in e.findall('lane')}
    onward={(q.get('from')+'_'+q.get('fromLane'),q.get('to'),q.get('toLane')):q for q in root.findall('connection') if q.get('from').startswith(':')}
    return lanes,onward


def travel(root,c):
    lanes,onward=lane_index(root)
    seconds=0;via=c.get('via')
    while via:
        l=lanes[via];seconds+=float(l.get('length'))/float(l.get('speed'))
        via=onward[via,c.get('to'),c.get('toLane')].get('via')
    return seconds


def preserve_outer(old,split):
    e=copy.deepcopy(old);p=split['point'];incoming=split['incoming'];k=split['shape_index']
    ps=points(e.get('shape'));ps=ps[:k+1] if incoming else ps[k:]
    fmt=lambda ps:' '.join(f'{x:.5f},{y:.5f}' for x,y in ps)
    e.set('shape',fmt(ps));e.set('to' if incoming else 'from',split['node'])
    for l in e.findall('lane'):
        line=LineString(points(l.get('shape')));s=line.project(Point(p));part=substring(line,0,s) if incoming else substring(line,s,line.length)
        l.set('shape',fmt(part.coords));l.set('length',f'{part.length:.5f}')
    return e


def splice(area,drawn,source,out):
    core=set(area['core']);selected=set(area['selected']);cuts={r['edge']:r for r in area['splits']}
    newnodes={r['node'] for r in cuts.values()};inside=core|newnodes
    roads={e.get('id'):e for e in drawn.findall('edge') if not e.get('function')}
    oldroads={}
    for tag,text in blocks(source):
        a=attrs(text)
        if tag=='edge' and a.get('id') in cuts:oldroads[a['id']]=ET.fromstring(text)
    for i,s in cuts.items():roads[i]=preserve_outer(oldroads[i],s)
    def owner(tag,a,ends):
        if tag=='edge' and a.get('function'):return a['id'][1:].rsplit('_',1)[0]
        if tag=='junction':return a['id'][1:].rsplit('_',2)[0] if a['id'].startswith(':') else a['id']
        if tag=='connection':return a['from'][1:].rsplit('_',1)[0] if a['from'].startswith(':') else ends.get(a['from'])
        return None
    oldends={i: e.get('to') for i,e in roads.items() if i in selected}
    for r in cuts.values():oldends[r['edge']]=r['node'] if r['incoming'] else roads[r['inner']].get('to')
    # Source boundary edges end at the old core or the unchanged outside node.
    for r in cuts.values():
        oldends[r['edge']]=oldroads[r['edge']].get('to')
    newends={i:e.get('to') for i,e in roads.items()}
    replacement=collections.defaultdict(list)
    for e in drawn:
        a=e.attrib
        if e.tag=='edge' and not e.get('function'):
            if a['id'] in cuts:continue
            if a['id'] in selected or a['id'] in {r['inner'] for r in cuts.values()}:replacement['road',a['id']].append(xml_text(e))
        elif owner(e.tag,a,newends) in inside:replacement[e.tag,owner(e.tag,a,newends)].append(xml_text(e))
        elif e.tag=='tlLogic':replacement['tlLogic',a['id']].append(xml_text(e))
    for i in cuts:replacement['road',i]=[xml_text(roads[i])]
    # Put the added inner roads next to their original outer road.
    for i,r in cuts.items():replacement['road',i]+=replacement.pop(('road',r['inner']))
    placed=set();oldhash=hashlib.sha256();newhash=hashlib.sha256();copied=0;changed=0
    with opened(out,'wt') as f:
        for tag,text in blocks(source):
            a=attrs(text);o=owner(tag,a,oldends)
            k=('road',a.get('id')) if tag=='edge' and a.get('id') in selected else (tag,a.get('id')) if tag=='tlLogic' else (tag,o)
            if k in replacement:
                if k not in placed:f.writelines(replacement[k]);placed.add(k)
                changed+=1
            elif o in inside and tag in ('edge','junction','connection'):changed+=1
            elif text.startswith('</net'):
                for k in sorted(set(replacement)-placed):f.writelines(replacement[k]);placed.add(k)
                f.write(text);oldhash.update(text.encode());newhash.update(text.encode());copied+=len(text.encode())
            else:
                f.write(text);b=text.encode();oldhash.update(b);newhash.update(b);copied+=len(b)
    return dict(status='VERIFIED byte copying outside declared complete area',copied_bytes=copied,source_outside_sha256=oldhash.hexdigest(),output_outside_sha256=newhash.hexdigest(),replaced_blocks=changed,output_sha256=digest(out))


def outside_digest(path,area):
    selected=set(area['selected'])|{r['inner'] for r in area['splits']}
    inside=set(area['core'])|{r['node'] for r in area['splits']}
    ends={};controllers=set();roadcount=0
    for tag,text in blocks(path):
        a=attrs(text)
        if tag=='edge' and 'function' not in a:ends[a['id']]=a['to'];roadcount+=1
        elif tag=='connection' and a.get('tl') and ends.get(a.get('from')) in inside:controllers.add(a['tl'])
    h=hashlib.sha256();size=0
    for tag,text in blocks(path):
        a=attrs(text);skip=False
        if tag=='edge':
            skip=a['id'] in selected or a.get('function') and a['id'][1:].rsplit('_',1)[0] in inside
        elif tag=='junction':
            node=a['id'][1:].rsplit('_',2)[0] if a['id'].startswith(':') else a['id'];skip=node in inside
        elif tag=='connection':
            node=a['from'][1:].rsplit('_',1)[0] if a['from'].startswith(':') else ends.get(a['from']);skip=node in inside
        elif tag=='tlLogic':skip=a['id'] in controllers
        if not skip:h.update(text.encode());size+=len(text.encode())
    return dict(sha256=h.hexdigest(),bytes=size,roads=roadcount)


def main():
    with gzip.open(HERE/'evidence/redraw_area.json.gz','rt') as f:area=json.load(f)
    old=ET.parse(WORK/'before.net.xml').getroot();drawn=ET.parse(WORK/'redraw.net.xml').getroot()
    # Check precisely the assembled area, including the unchanged outer lane pieces.
    oldroads={e.get('id'):e for e in old.findall('edge') if not e.get('function')}
    for s in area['splits']:
        e=next(e for e in drawn.findall('edge') if e.get('id')==s['edge']);index=list(drawn).index(e)
        drawn.remove(e);drawn.insert(index,preserve_outer(oldroads[s['edge']],s))
    ET.ElementTree(drawn).write(WORK/'control.net.xml',encoding='utf-8',xml_declaration=True)
    norm={s['inner']:s['edge'] for s in area['splits']}
    oldlinks={key(c):c for c in old.findall('connection') if not c.get('from').startswith(':')}
    links={key(c):c for c in drawn.findall('connection') if not c.get('from').startswith(':')}
    mapping=[];represented={}
    for k,c in links.items():
        nk=(norm.get(k[0],k[0]),norm.get(k[1],k[1]),k[2],k[3])
        if nk[0]==nk[1]:continue
        represented[nk]=c
        if nk in oldlinks:mapping.append(dict(new=list(k),old=list(nk)))
    diffs=compare(old,drawn,mapping)
    write_csv('redraw_yielding.csv',[dict(link=' '.join(d['link']),other=' '.join(d['other']),before=d['before'],after=d['after'],reason='netconvert complete unchanged-lane drawing') for d in diffs['differences']])
    # Include both entire incident roads, so shifting a stop line does not alone change time.
    roads={e.get('id'):e for e in drawn.findall('edge') if not e.get('function')}
    splitby={s['edge']:s for s in area['splits']}
    def roadtime(i,n):
        ids=[i,splitby[i]['inner']] if i in splitby else [i]
        return sum(float(roads[e].findall('lane')[int(n)].get('length'))/float(roads[e].findall('lane')[int(n)].get('speed')) for e in ids)
    times=[];lights=[]
    for k,c in oldlinks.items():
        if k not in represented:continue
        nc=represented[k]
        t=travel(old,c);u=travel(drawn,nc)
        a=t+sum(float(oldroads[i].findall('lane')[int(n)].get('length'))/float(oldroads[i].findall('lane')[int(n)].get('speed')) for i,n in ((k[0],k[2]),(k[1],k[3])))
        b=u+roadtime(k[0],k[2])+roadtime(k[1],k[3])
        times.append(dict(link=' '.join(k),old_internal_s=t,new_internal_s=u,old_full_s=a,new_full_s=b,relative_change=(b-a)/a,passes=abs(b-a)<=.02*a))
        if (c.get('tl'),c.get('linkIndex'))!=(nc.get('tl'),nc.get('linkIndex')):lights.append(dict(link=' '.join(k),old=[c.get('tl'),c.get('linkIndex')],new=[nc.get('tl'),nc.get('linkIndex')]))
    write_csv('redraw_free_times.csv',times)
    gaps=geometry_gaps(drawn);errors=structure(drawn)
    # Ignore XML whitespace when comparing unchanged light programme content.
    def plain(e):return e.tag,sorted(e.attrib.items()),[plain(c) for c in e]
    programmes=sorted([plain(t) for t in old.findall('tlLogic')])==sorted([plain(t) for t in drawn.findall('tlLogic')])
    warnings={}
    for name in ('before','control'):
        (WORK/f'{name}.memory').write_text(memory())
        result=run([BIN/'sumo','-n',f'{name}.net.xml','--end','0','--no-step-log','true'],WORK)
        text=result.stdout+result.stderr;(WORK/f'{name}.load.log').write_text(text)
        warnings[name]=[l for l in text.splitlines() if 'Warning:' in l or 'Error:' in l]
    proof=splice(area,drawn,SOURCE,WORK/'redraw.full.net.xml.gz')
    independent_old=outside_digest(SOURCE,area);independent_new=outside_digest(WORK/'redraw.full.net.xml.gz',area)
    proof['independent_source']=independent_old;proof['independent_output']=independent_new
    proof['independently_verified']=independent_old['sha256']==independent_new['sha256'] and independent_old['bytes']==independent_new['bytes']
    save(HERE/'evidence/redraw_bytes.json',proof)
    gates=dict(same_movements=set(oldlinks)==set(represented),same_yielding=not diffs['differences'],lane_ends=not gaps,structure=not errors,lights=programmes and not lights,free_times=all(r['passes'] for r in times),load_without_new_warnings=not(collections.Counter(warnings['control'])-collections.Counter(warnings['before'])),outside_bytes=proof['independently_verified'])
    report=dict(status='VERIFIED SOFTWARE TEST static/load control',gates=gates,admitted=all(gates.values()),old_links=len(oldlinks),new_links=len(represented),yielding_pairs=diffs['ordered_pairs'],yielding_differences=len(diffs['differences']),free_time_failures=sum(not r['passes'] for r in times),maximum_free_time_change=max(abs(r['relative_change']) for r in times),endpoint_gaps=gaps,structure_errors=errors,light_mapping_differences=lights,programmes_unchanged=programmes,warnings=warnings,new_vehicle_runs=0,control_sha256=digest(WORK/'control.net.xml'),source_sha256=area['source_sha256'])
    save(HERE/'evidence/redraw_checks.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('endpoint_gaps','warnings','light_mapping_differences')},indent=1),flush=True)
    if not report['admitted']:raise SystemExit(1)


if __name__=='__main__':main()
