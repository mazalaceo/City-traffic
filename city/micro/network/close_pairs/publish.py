"""Apply already gated local groups together to a supplied review map."""
import argparse
import collections
import json
from pathlib import Path
from model import HERE, attrs, blocks, digest, save, write_map


def key(tag,text):
    a=attrs(text)
    if tag in ('edge','junction','type','tlLogic'):return (tag,a['id'])
    if tag=='connection':return (tag,*(a.get(k,'') for k in ('from','to','fromLane','toLane')))
    return None


def publish(source,target,gates):
    """No converter or simulations: require exact input and accepted local proofs."""
    head,parts=blocks(source)
    replacements={};additions=collections.defaultdict(list);sources={}
    for gid,report in gates.items():
        if report['status']!='GATES_PASSED':continue
        before=HERE/report.get('local_before',str(Path('.work')/gid/'before.net.xml.gz'))
        after=HERE/report['candidate']
        if digest(before)!=report['source_sha256'] or digest(after)!=report['target_sha256']:
            raise ValueError('gated local map changed: '+gid)
        full_source_sha256=report.get('full_source_sha256')
        if full_source_sha256 is None:
            full_source_sha256=json.loads(Path(str(before)+'.area.json').read_text())['source_sha256']
        if full_source_sha256!=digest(source):raise ValueError('full source differs: '+gid)
        oldparts,newparts=blocks(before)[1],blocks(after)[1]
        old={key(t,s):(t,s) for t,s in oldparts if key(t,s)}
        new={key(t,s):(t,s) for t,s in newparts if key(t,s)}
        for k in old.keys()|new.keys():
            if old.get(k)==new.get(k):continue
            if k in sources:raise ValueError('groups share a changed element: '+gid+' '+sources[k])
            sources[k]=gid
            if k in old:replacements[k]=(old[k],new.get(k))
            else:additions[k[0]].append(new[k])
    if not sources:raise ValueError('no group passed the gates')
    original_keys=[key(t,s) for t,s in parts if key(t,s)]
    if len(set(original_keys))!=len(original_keys):
        raise ValueError('duplicate source element key')
    new_keys=[key(t,s) for rows in additions.values() for t,s in rows]
    if set(new_keys)&set(original_keys) or len(set(new_keys))!=len(new_keys):
        raise ValueError('new element ID already exists')
    found=set();done=set();out=[];unchanged=0
    for tag,text in parts:
        if tag in additions and tag not in done:
            out.extend(additions[tag]);done.add(tag)
        k=key(tag,text)
        if k in replacements:
            expected,new=replacements[k]
            if (tag,text)!=expected:raise ValueError('source text differs at '+str(k))
            found.add(k)
            if new:out.append(new)
        else:out.append((tag,text));unchanged+=1
    if found!=replacements.keys():raise ValueError('some gated edits are missing from the source')
    if additions.keys()-done:raise ValueError('missing insertion section')
    write_map(target,head,out)
    proof=dict(status='VERIFIED sparse review graft; SOFTWARE TEST; owner decision required',
               source_sha256=digest(source),target_sha256=digest(target),
               changed_elements=len(sources),unchanged_elements=unchanged,
               groups=sorted(set(sources.values())))
    save(str(target)+'.proof.json',proof)
    return proof


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('target',type=Path);p.add_argument('gates',type=Path)
    a=p.parse_args();print(json.dumps(publish(a.source,a.target,json.loads(a.gates.read_text())),indent=2))


if __name__=='__main__':main()
