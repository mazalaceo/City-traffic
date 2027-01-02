"""Extend the copied pair graft to disconnected groups in one converter call."""
import argparse
import collections
import json
import math
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from model import BIN, HERE, Network, attrs, blocks, classify, digest, opened, points, replace, save, write_map
from process import execute, simulate, warnings
from join_pair import ways_through
from permissions import class_paths
from priority import check_priority
from make_one_way import prune


class GateRefusal(ValueError):
    def __init__(self,reason,parts):
        super().__init__(reason)
        self.review_parts=parts


def owned(identifier,nodes):
    return any(identifier.startswith(':'+n+'_') for n in nodes)


def signature(net,nodes):
    return {p[:4] for p in net.paths(nodes) if not net.back(p[0],p[1])}


def check_paths(before,after,nodes,name):
    all_old={p[:4] for p in before.paths(nodes)}
    all_new={p[:4] for p in after.paths({name})}
    if all_old-all_new:
        raise ValueError('existing lane turn removed: '+str(sorted(all_old-all_new)))
    old, new = signature(before,nodes), signature(after,{name})
    if old != new:
        raise ValueError(f'lane paths changed: lost {sorted(old-new)}; new {sorted(new-old)}')
    high = {p[:4] for p in before.paths(nodes) if p[4] and not before.back(p[0],p[1])}
    now = {p[:4] for p in after.paths({name}) if p[4]}
    if high-now:
        raise ValueError('old priority path now gives way: '+str(sorted(high-now)))
    return old


def graft(head,parts,drawing,nodes,name):
    """The pair helper's sparse graft, with endpoint and field gates added."""
    before, drawn = Network(parts), Network(drawing)
    nodes = set(nodes)
    inner = before.inner(nodes)
    arms = {e for n in nodes for e in before.at[n]}-inner
    into = {e for e in arms if before.edges[e]['to'] in nodes}
    if arms-drawn.edges.keys():
        raise ValueError('drawing lost incident streets')
    texts = {attrs(t)['id']:t for g,t in parts if g=='edge' and 'from' in attrs(t)}
    new_edges, shifts = {}, {}
    for eid in sorted(arms):
        a,b = before.edges[eid],drawn.edges[eid]
        for key in set(a)|set(b):
            if key not in ('from','to','shape','lanes') and a.get(key)!=b.get(key):
                raise ValueError('street field changed: '+eid+' '+key)
        if len(a['lanes']) != len(b['lanes']):
            raise ValueError('lane count changed: '+eid)
        replacements=[]
        for old,new in zip(a['lanes'],b['lanes']):
            for key in set(old)|set(new):
                if key not in ('shape','length') and old.get(key)!=new.get(key):
                    raise ValueError('lane field changed: '+eid+' '+key)
            p,q=points(old['shape']),points(new['shape'])
            far = -1 if a['from'] in nodes else 0
            local = 0 if a['from'] in nodes else -1
            if math.dist(p[far],q[far]) > .02:
                raise ValueError('far endpoint moved: '+eid)
            # Keep the old far point exactly, including its rounding.
            q[far]=p[far]
            shift=math.dist(p[local],q[local])
            reduction=float(old['length'])-float(new['length'])
            if abs(reduction) > shift+.03:
                raise ValueError('length changed beyond endpoint shift: '+eid)
            # Every intermediate shape point outside the changed end stays fixed.
            # If the converter redraws the road interior, reject it.
            if len(p)!=len(q) or any(math.dist(x,y)>.02 for x,y in zip(p[1:-1],q[1:-1])):
                raise ValueError('street interior redrawn: '+eid)
            shape=old['shape'].split()
            shape[local]=new['shape'].split()[local]
            replacements.append((' '.join(shape),new['length']))
            shifts[old['id']]=dict(local_shift_m=shift,length_change_m=-reduction)
        it=iter(replacements)
        def lane(match):
            shape,length=next(it)
            return replace(replace(match[0],'shape',shape),'length',length)
        t=re.sub(r'<lane [^\n]*',lane,texts[eid])
        first,sep,rest=t.partition('\n')
        for key in ('from','to'):
            if a[key] in nodes:
                first=replace(first,key,name)
        new_edges[eid]=first+sep+rest
    add=collections.defaultdict(list)
    for tag,text in drawing:
        a=attrs(text)
        if (tag in ('edge','junction') and (a['id']==name or owned(a['id'],{name}))
                or tag=='connection' and (a['from'] in into or owned(a['from'],{name}))):
            add[tag].append((tag,text))
    if not any(tag=='junction' and attrs(t)['id']==name for tag,t in add['junction']):
        raise ValueError('converter did not create the named crossing')
    out,done=[],set()
    def permitted(tag,a):
        return (tag=='edge' and (a.get('id') in inner|arms or owned(a.get('id',''),nodes))
                or tag=='junction' and (a.get('id') in nodes or owned(a.get('id',''),nodes))
                or tag=='connection' and (a['from'] in into|inner or owned(a['from'],nodes)))
    unchanged=[]
    for tag,text in parts:
        a=attrs(text)
        if tag in add and tag not in done:
            out.extend(add[tag]);done.add(tag)
        if tag in ('edge','junction') and (a['id'] in inner or owned(a['id'],nodes)):
            continue
        if tag=='junction' and a['id'] in nodes:
            continue
        if tag=='connection' and (a['from'] in into|inner or owned(a['from'],nodes)):
            continue
        out.append((tag,new_edges.get(a.get('id'),text) if tag=='edge' else text))
        if not permitted(tag,a):
            unchanged.append((tag,text))
    # Exclude the newly inserted group elements before comparing ordered source text.
    filtered=[]
    for tag,text in out:
        a=attrs(text)
        new_owned=(tag in ('edge','junction') and (a.get('id')==name or owned(a.get('id',''),{name}))
                   or tag=='connection' and owned(a['from'],{name}))
        if not new_owned and not permitted(tag,a):
            filtered.append((tag,text))
    if filtered!=unchanged:
        raise ValueError('text outside the group changed')
    after=Network(out)
    try:
        paths=check_paths(before,after,nodes,name)
        old_classes=class_paths(parts,nodes);new_classes=class_paths(out,{name})
        removed=old_classes-new_classes
        added={p for p in new_classes-old_classes if not after.back(p[0],p[1])}
        if removed or added:
            raise ValueError('vehicle-class ways changed: lost '+str(sorted(removed))+'; new '+str(sorted(added)))
        priority_relations=check_priority(parts,out,nodes,name)
    except ValueError as exc:
        raise GateRefusal(str(exc),out) from exc
    old_ways=ways_through(parts,nodes)
    new_ways=ways_through(out,{name})
    if {p for p in old_ways if not before.back(*p)} != {p for p in new_ways if not after.back(*p)}:
        raise ValueError('external street reachability changed')
    return out,dict(removed_streets=sorted(inner),incident_streets=sorted(arms),
                    unchanged_elements=len(unchanged),lane_paths=len(paths),ways_through=len(new_ways),
                    priority_relations=priority_relations,
                    lane_shifts=shifts,byte_gate=True)


def isolated(netfile,paths,folder):
    """Drive every new endpoint lane path alone; no concurrent vehicles."""
    folder=Path(folder)
    _,parts=blocks(netfile)
    net=Network(parts)
    rows=[]
    for i,(a,b,la,lb) in enumerate(sorted(paths)):
        case=folder/str(i)
        case.mkdir(parents=True,exist_ok=True)
        routes=case/'one.rou.xml'
        root=ET.Element('routes')
        ET.SubElement(root,'vType',id='probe_type',length='5',minGap='2.5',
                      lcStrategic='-1',lcCooperative='-1',lcSpeedGain='0',lcKeepRight='0',lcOpposite='0')
        length=float(net.edges[a]['lanes'][int(la)]['length'])
        v=ET.SubElement(root,'vehicle',id='probe',type='probe_type',depart='0',departLane=la,
                        departPos=str(max(0,length-15)),arrivalLane=lb)
        ET.SubElement(v,'route',edges=a+' '+b)
        ET.ElementTree(root).write(routes)
        result=simulate(netfile,routes,case,42,600)
        records=result.get('records',[])
        good=(result['returncode']==0 and not result['warnings'] and not result.get('collisions')
              and len(records)==1 and float(records[0]['arrival'])>=0
              and records[0]['departLane']==a+'_'+la and records[0]['arrivalLane']==b+'_'+lb)
        rows.append(dict(path=[a,b,la,lb],passed=good,warnings=result['warnings']))
        save(case/'result.json',result)
        if not good:
            return rows,False
    return rows,True


def join_many(source,groups,folder):
    """Return individual review maps; never publish a city map automatically."""
    ids=[g['id'] for g in groups]
    if len(ids)!=len(set(ids)):raise ValueError('duplicate group ID')
    if any(len(g['nodes'])!=len(set(g['nodes'])) or len(g['nodes'])<2 for g in groups):
        raise ValueError('a group needs at least two distinct nodes')
    folder=Path(folder).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    expected=dict(source_sha256=digest(source),groups=[dict(id=g['id'],nodes=sorted(g['nodes']),
                  local_sha256=digest(g['source']) if 'source' in g else None) for g in groups],
                  code={name:digest(HERE/name) for name in ('join_groups.py','join_pair.py','permissions.py','priority.py','model.py','process.py','PLAN.md')})
    manifest=folder/'manifest.json'
    gatefile=folder/'gates.json'
    if manifest.exists():
        cached=json.loads(manifest.read_text())
        if cached['inputs']!=expected:
            raise ValueError('stale static inputs: choose a fresh output folder')
        if not cached.get('complete'):
            raise ValueError('interrupted static stage: choose a fresh output folder')
        if digest(gatefile)!=cached['gates_sha256']:
            raise ValueError('static gate record changed')
        reports=json.loads(gatefile.read_text())
        for report in reports.values():
            if report['status']=='GATES_PASSED' and digest(HERE/report['candidate'])!=report['target_sha256']:
                raise ValueError('gated candidate changed')
            if report['status']=='GATES_PASSED' and digest(HERE/report['local_before'])!=report['source_sha256']:
                raise ValueError('gated local source changed')
            if 'review_candidate' in report and digest(HERE/report['review_candidate'])!=report['review_target_sha256']:
                raise ValueError('rejected inspection drawing changed')
            if 'review_local_before' in report and digest(HERE/report['review_local_before'])!=report['review_source_sha256']:
                raise ValueError('rejected local source changed')
        return reports
    if gatefile.exists():
        raise ValueError('unsigned historical static stage: choose a fresh output folder')
    save(manifest,dict(inputs=expected,complete=False))
    def persist(reports):
        save(gatefile,reports)
        complete=all('reason' in r for r in reports.values())
        save(manifest,dict(inputs=expected,complete=complete,gates_sha256=digest(gatefile)))
    head,parts=blocks(source)
    net=Network(parts)
    reports,eligible,seen={},[],set()
    for group in groups:
        gid,nodes=group['id'],set(group['nodes'])
        report=dict(status='REFUSED',nodes=sorted(nodes))
        reports[gid]=report
        if nodes-seen==set() or nodes&seen:
            report['reason']='overlapping or duplicate group';continue
        seen|=nodes
        if nodes-net.nodes.keys():
            report['reason']='unknown node';continue
        category,reason=classify(net,nodes)
        if category!='a_possible':
            report['reason']=category+': '+reason;continue
        controls={net.nodes[n]['type'] for n in nodes}-{'priority','right_before_left'}
        if controls:
            report['reason']='unsupported priority control needs its own drawing: '+str(sorted(controls));continue
        eligible.append(group)
    if not eligible:
        persist(reports)
        return reports
    # One combined cut-out: incident roads preserve complete outside endpoints.
    allnodes={n for g in eligible for n in g['nodes']}
    keep={e for n in allnodes for e in net.at[n]}
    # Keep one ring of neighbours to stabilize converter boundary geometry.
    near={net.edges[e][k] for e in keep for k in ('from','to')}
    keep|={e for n in near for e in net.at[n]}
    cutparts,_=prune(head,parts,net.edges.keys()-keep,cut=True)
    usednodes={net.edges[e][k] for e in keep for k in ('from','to')}
    usedlights={attrs(t)['tl'] for tag,t in cutparts if tag=='connection' and 'tl' in attrs(t)}
    cutparts=[(tag,t) for tag,t in cutparts if not
              (tag=='junction' and not attrs(t)['id'].startswith(':') and attrs(t)['id'] not in usednodes
               or tag=='tlLogic' and attrs(t)['id'] not in usedlights)]
    cut=folder/'combined.net.xml.gz'
    write_map(cut,head,cutparts)
    draft=folder/'declared_input.net.xml.gz'
    kinds={n:('priority' if any(net.nodes[k]['type']=='priority' for k in group['nodes']) else 'right_before_left')
           for group in eligible for n in group['nodes']}
    draftparts=[(tag,replace(text,'type',kinds[attrs(text)['id']]))
                if tag=='junction' and attrs(text)['id'] in kinds else (tag,text)
                for tag,text in cutparts]
    write_map(draft,head,draftparts)
    root=ET.Element('nodes')
    for g in eligible:
        kind='priority' if any(net.nodes[n]['type']=='priority' for n in g['nodes']) else 'right_before_left'
        ET.SubElement(root,'join',nodes=' '.join(g['nodes']),id='joined_'+g['id'],type=kind)
    nodefile=folder/'join.nod.xml'
    ET.ElementTree(root).write(nodefile)
    drawingfile=folder/'drawing.net.xml.gz'
    execution=execute([BIN/'netconvert','--sumo-net-file',draft,'--node-files',nodefile,
                       '--output-file',drawingfile,'--offset.disable-normalization','true',
                       '--geometry.remove','false','--no-turnarounds','true'],folder/'converter')
    if execution['returncode']:
        for g in eligible:
            reports[g['id']]['reason']='converter failed: '+(folder/'converter'/'console.txt').read_text()[-1200:]
        persist(reports)
        return reports
    _,drawing=blocks(drawingfile)
    # Gate converter warnings against an unchanged conversion of the SAME cut-out.
    baseline=folder/'baseline.net.xml.gz'
    execution=execute([BIN/'netconvert','--sumo-net-file',cut,'--output-file',baseline,
                       '--offset.disable-normalization','true','--geometry.remove','false',
                       '--no-turnarounds','true'],folder/'baseline_converter')
    def normalized(messages):
        result=collections.Counter()
        for message,count in messages.items():
            for group in eligible:
                for node in sorted(group['nodes'],key=len,reverse=True):
                    message=message.replace("'"+node+"'","'joined_"+group['id']+"'")
            result[message]+=count
        return result
    newwarn=normalized(warnings(folder/'converter'))-normalized(warnings(folder/'baseline_converter'))
    for g in eligible:
        gid=g['id'];name='joined_'+gid
        report=reports[gid]
        try:
            localwarn={m:n for m,n in newwarn.items() if name in m or not any('joined_'+other['id'] in m for other in eligible)}
            if execution['returncode'] or localwarn:
                raise ValueError('new converter warnings or baseline failure: '+str(localwarn))
            if 'source' in g:
                local_source=Path(g['source']).resolve()
                area_file=Path(str(local_source)+'.area.json')
                full_source_sha256=json.loads(area_file.read_text())['source_sha256'] if area_file.exists() else expected['source_sha256']
            else:
                from cut_area import network
                local_source=folder/'auto_sources'/gid/'before.net.xml.gz'
                xs=[float(net.nodes[n]['x']) for n in g['nodes']]
                ys=[float(net.nodes[n]['y']) for n in g['nodes']]
                rect=(min(xs)-300,min(ys)-300,max(xs)+300,max(ys)+300)
                network(cut,local_source,rect=rect)
                full_source_sha256=expected['source_sha256']
            local_head,local_parts=blocks(local_source)
            out,proof=graft(local_head,local_parts,drawing,g['nodes'],name)
            case=folder/gid
            case.mkdir(exist_ok=True)
            target=case/'candidate.net.xml.gz'
            write_map(target,local_head,out)
            after=Network(out)
            paths={(c['from'],c['to'],c['fromLane'],c['toLane']) for e in after.at[name]
                   if after.edges[e]['to']==name for c in after.next[e]}
            rows,good=isolated(target,paths,case/'isolated')
            save(case/'isolated.json',rows)
            if not good:
                raise ValueError('isolated-car gate failed')
            # Zero-demand source/after loads also expose new inherited-map warnings.
            empty=case/'empty.rou.xml';empty.write_text('<routes/>')
            oldload=simulate(local_source,empty,case/'load_before',42,0)
            newload=simulate(target,empty,case/'load_after',42,0)
            if oldload['returncode'] or newload['returncode'] or collections.Counter(newload['warnings'])-collections.Counter(oldload['warnings']):
                raise ValueError('new load warning or load failure')
            report.update(status='GATES_PASSED',proof=proof,isolated_paths=len(rows),
                          source_sha256=digest(local_source),target_sha256=digest(target),
                          local_before=os.path.relpath(local_source,HERE),full_source_sha256=full_source_sha256,
                          candidate=os.path.relpath(target,HERE),reason='all implemented gates passed')
        except (ValueError,KeyError) as exc:
            report['reason']=str(exc)
            if isinstance(exc,GateRefusal):
                review=folder/gid/'REFUSED.net.xml.gz'
                write_map(review,local_head,exc.review_parts)
                report.update(review_candidate=os.path.relpath(review,HERE),
                              review_target_sha256=digest(review),review_source_sha256=digest(local_source),
                              review_local_before=os.path.relpath(local_source,HERE),full_source_sha256=full_source_sha256)
        persist(reports)
    return reports


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('groups',type=Path,help='JSON list, or an object containing groups')
    p.add_argument('folder',type=Path)
    a=p.parse_args()
    with opened(a.groups) as stream:
        groups=json.load(stream)
    print(json.dumps(join_many(a.source,groups.get('groups',[]) if isinstance(groups,dict) else groups,a.folder),indent=2))


if __name__=='__main__':
    main()
