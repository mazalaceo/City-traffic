"""Check the named control's twelve ways on the refused inspection drawing."""
import json
from model import HERE, Network, blocks, digest, save
from join_pair import ways_through
from join_groups import isolated, signature
from move_trips import remap


def control(tag='review'):
    evidence=HERE/'evidence';work=HERE/'.work'
    source=json.loads((evidence/'inventory.json').read_text())['positive_control']
    gate=json.loads((evidence/'gates.json').read_text())[source['id']]
    drawing=HERE/gate['review_candidate']
    parts=blocks(drawing)[1];net=Network(parts);name='joined_'+source['id']
    paths={(c['from'],c['to'],c['fromLane'],c['toLane']) for e in net.at[name]
           if net.edges[e]['to']==name for c in net.next[e]}
    ways=ways_through(parts,{name})
    original=Network(blocks(work/source['id']/'before.net.xml.gz')[1])
    exact=(signature(original,source['nodes'])==signature(net,{name}))
    if len(ways)!=12 or not exact:raise ValueError('positive-control movement set differs')
    rows,passed=isolated(drawing,paths,work/('control_isolated_'+tag))
    report=dict(status='VERIFIED SOFTWARE TEST; rejected inspection drawing only',
                nodes=source['nodes'],ways=sorted(ways),ways_count=len(ways),
                original_lane_endpoints_equal=exact,isolated=rows,isolated_passed=passed,
                accepted=False,reason=json.loads((evidence/'gates.json').read_text())[source['id']]['reason'],
                drawing_sha256=digest(drawing))
    translation_dir=work/('control_translation_'+tag)
    translation_dir.mkdir(exist_ok=True)
    before=work/source['id']/'before.rou.xml'
    after=translation_dir/'after.rou.xml'
    ledger=translation_dir/'moved_ends.json'
    oldmap=work/source['id']/'before.net.xml.gz'
    if after.exists():
        translation=json.loads(ledger.read_text())
        expected=dict(source_sha256=digest(before),target_sha256=digest(after),
                      oldmap_sha256=digest(oldmap),newmap_sha256=digest(drawing),code_sha256=digest(HERE/'move_trips.py'))
        if any(translation.get(k)!=v for k,v in expected.items()):
            raise ValueError('stale control translation')
    else:
        translation=remap(before,after,oldmap,drawing,ledger)
    report['trip_translation']=dict(vehicles=translation['vehicles'],lost=translation['lost'],
                                    moved_ends=translation['moved_ends'],changed_routes=translation['changed_routes'],accepted=False)
    save(evidence/'control.json',report)
    print('Positive control:',len(ways),'ways;',sum(r['passed'] for r in rows),'of',len(paths),
          'isolated paths passed; accepted=False;',report['reason'],flush=True)
    print('Trip translation:',translation['vehicles'],'vehicles;',translation['lost'],'lost;',
          len(translation['moved_ends']),'moved ends;',translation['changed_routes'],'changed routes; inspection only',flush=True)
    return report


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--tag',default='review')
    control(parser.parse_args().tag)
