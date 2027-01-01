"""Lane changes only after the serial unchanged-lane control passes."""
import copy
import json
import xml.etree.ElementTree as ET
from common import HERE,BIN,TARGET,way,run,save
from local_redraw import WORK
from old_method import flare


def build(case):
    if not json.loads((HERE/'evidence/local_run_verdict.json').read_text())['passed']:raise RuntimeError('Control not admitted')
    trees={s:ET.parse(WORK/f'redraw.{s}.xml') for s in ('nod','edg','con','tll')}
    targets={e.get('id') for e in trees['edg'].getroot() if e.tag=='edge' and way(e.get('id')) in TARGET}
    changes=targets-({flare.LAST} if case=='flare' else set())
    if case=='flare':
        root=trees['edg'].getroot();e=next(e for e in root if e.get('id')==flare.PREVIOUS)
        left,right,node=flare.split_edge(e,plain=True);root.remove(e);root.extend([left,right]);trees['nod'].getroot().append(node)
    for e in trees['edg'].getroot():
        if e.get('id') not in changes:continue
        e.set('numLanes','2');lanes=e.findall('lane')
        for l in lanes:e.remove(l)
        for n,l in enumerate(lanes[1:3]):l.set('index',str(n));e.append(l)
    chosen={};mapping=[]
    for suffix in ('con','tll'):
        root=trees[suffix].getroot();groups={}
        for c in list(root):
            if c.tag!='connection' or not c.get('to'):continue
            old=tuple(c.get(k) for k in ('from','to','fromLane','toLane'))
            root.remove(c)
            if old[:2]==('1428339667#1.redraw','1010694249') and old[2] in ('0','3'):continue
            new=copy.deepcopy(c)
            for field,lane in [('from','fromLane'),('to','toLane')]:
                if c.get(field) in changes and not(case=='flare' and field=='from' and c.get(field)==flare.PREVIOUS):new.set(lane,str(min(int(c.get(lane))//2,1)))
            if case=='flare' and c.get('from')==flare.PREVIOUS:new.set('from',flare.TAIL)
            key=tuple(new.get(k) for k in ('from','to','fromLane','toLane'))
            score=sum(abs(int(c.get(lane))-(int(new.get(lane))+1)) for field,lane in [('from','fromLane'),('to','toLane')] if c.get(field) in changes)
            groups.setdefault(key,[]).append((score,old,new))
        for key,values in groups.items():
            score,old,new=min(values,key=lambda x:(x[0],x[1]));root.append(new)
            if suffix=='con':mapping.append(dict(new=list(key),old=list(old)))
    if case=='flare':
        for a,b in [('0','0'),('0','1'),('1','2'),('1','3')]:ET.SubElement(trees['con'].getroot(),'connection',{'from':flare.PREVIOUS,'to':flare.TAIL,'fromLane':a,'toLane':b})
    rules=[('-1000000043572.redraw->1010694249~10','-1000000043573.redraw->1010694249~10'),('443496061#4~16.redraw->1428339672#1','-198680844#5~4.redraw->1428339672#1')]
    ids={e.get('id') for e in trees['edg'].getroot() if e.tag=='edge'}
    def resolve(move):return '->'.join(e if e in ids else e.removesuffix('.redraw') for e in move.split('->'))
    for winner,loser in rules:ET.SubElement(trees['con'].getroot(),'prohibition',prohibitor=resolve(winner),prohibited=resolve(loser))
    for s,t in trees.items():t.write(WORK/f'{case}.{s}.xml',encoding='utf-8')
    result=run([BIN/'netconvert','-n',f'{case}.nod.xml','-e',f'{case}.edg.xml','-x',f'{case}.con.xml','-i',f'{case}.tll.xml','-t','plain.typ.xml','--offset.disable-normalization','true','--no-turnarounds','true','-o',f'{case}.drawn.xml'],WORK)
    (WORK/f'{case}.build.log').write_text(result.stdout+result.stderr)
    save(HERE/f'evidence/local_{case}_mapping.json',mapping)
    print(case,'built',len(mapping),'represented links',flush=True)


if __name__=='__main__':
    for case in ('two','flare'):build(case)
