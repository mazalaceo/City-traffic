"""Keep the old who-yields-to-whom relations, even on partly minor paths."""
import collections
import xml.etree.ElementTree as ET
from model import Network, attrs


def path_rows(parts,nodes):
    net=Network(parts);nodes=set(nodes);inner=net.inner(nodes)
    rows={};inside=collections.defaultdict(list)
    for tag,text in parts:
        if tag=='junction':
            node=ET.fromstring(text);lanes=node.get('intLanes','').split();requests=node.findall('request')
            if not requests:continue
            if len(requests)!=len(lanes):raise ValueError('unclear priority request table')
            for i,(lane,row) in enumerate(zip(lanes,requests)):
                if any(len(row.get(k,''))!=len(lanes) for k in ('response','foes')):
                    raise ValueError('unclear priority request bits')
                rows[lane]=(node.get('id'),i,row.get('response')[::-1],row.get('foes')[::-1])
        elif tag=='connection' and attrs(text)['from'].startswith(':'):
            c=attrs(text);inside[c['from']+'_'+c['fromLane']].append(c)
    def crossing_rows(c):
        if 'via' not in c:
            if c.get('state') not in ('M','O'):raise ValueError('missing minor-path priority requests')
            return set()
        todo=[c['via']];seen=set();result=set()
        while todo:
            lane=todo.pop()
            if lane in seen:continue
            seen.add(lane)
            if lane not in rows:raise ValueError('unresolved internal priority: '+lane)
            result.add(rows[lane])
            for nxt in inside[lane]:
                if (nxt['to'],nxt['toLane'])==(c['to'],c['toLane']) and 'via' in nxt:todo.append(nxt['via'])
        return result
    result={}
    incoming={e for n in nodes for e in net.at[n]
              if net.edges[e]['to'] in nodes and net.edges[e]['from'] not in nodes}
    for entry in incoming:
        for index in range(len(net.edges[entry]['lanes'])):
            start=(entry,str(index));todo=[start];seen=set();links=[];back=collections.defaultdict(set);exits=set()
            while todo:
                state=todo.pop()
                if state in seen:continue
                seen.add(state)
                for c in net.next[state[0]]:
                    if c['fromLane']!=state[1]:continue
                    end=(c['to'],c['toLane']);links.append((state,end,c));back[end].add(state)
                    if c['to'] in inner:todo.append(end)
                    else:exits.add(end)
            for end in exits:
                reverse=set();todo=[end]
                while todo:
                    state=todo.pop()
                    if state in reverse:continue
                    reverse.add(state);todo.extend(back[state])
                key=(entry,end[0],str(index),end[1]);used=set()
                for a,b,c in links:
                    if a in seen and b in reverse:used.update(crossing_rows(c))
                result[key]=used
    return result


def check_priority(before,after,nodes,name):
    old=path_rows(before,nodes);new=path_rows(after,{name});count=0
    for p,p_rows in old.items():
        for q,q_rows in old.items():
            if p==q:continue
            preferred=any(a[0]==b[0] and a[2][b[1]]=='0' and b[2][a[1]]=='1' for a in p_rows for b in q_rows)
            if not preferred:continue
            for a in new[p]:
                for b in new[q]:
                    if a[0]==b[0] and (a[3][b[1]]=='1' or b[3][a[1]]=='1'):
                        if a[2][b[1]]!='0' or b[2][a[1]]!='1':
                            raise ValueError('priority relation changed: '+str(p)+' over '+str(q))
            count+=1
    return count
