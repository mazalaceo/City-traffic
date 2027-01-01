"""Apply a passing PROVISIONAL text patch to the supplied v25p file."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from common import HERE,digest,save
from apply_text import apply


def passing_cases(summary):
    return [c for c in ('two','flare') if all(any(r['demand']==d and r['case']==c and r['passed'] for r in summary) for d in ('D_s42','N_s42'))]


def content_hash(path):
    h=hashlib.sha256()
    with gzip.open(path,'rb') if str(path).endswith('.gz') else open(path,'rb') as f:
        for part in iter(lambda:f.read(1024*1024),b''):h.update(part)
    return h.hexdigest()


def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--source',required=True);a.add_argument('--out',required=True);a.add_argument('--case',choices=('two','flare'))
    args=a.parse_args();report=json.loads((HERE/'evidence/round3_verdict.json').read_text());passed=passing_cases(report['summary'])
    case=args.case or (passed[0] if passed else None)
    if case not in passed:raise RuntimeError('No passing drawing selected; see round3_verdict.json')
    check=json.loads((HERE/f'evidence/{case}_checks.json').read_text());proof=json.loads((HERE/f'evidence/{case}_bytes.json').read_text())
    if not check['admitted'] or not proof['admitted']:raise RuntimeError('Static/byte proof blocked')
    for demand in ('D_s42','N_s42'):
        for seed in range(42016,42021):
            record=json.loads((HERE/f'evidence/round3_runs/{demand}_{case}_{seed}.json').read_text())
            if record['signature']['net']!=check['candidate_sha256']:raise RuntimeError('Stale comparison input')
    out=Path(args.out);out.parent.mkdir(parents=True,exist_ok=True)
    apply(Path(args.source),HERE/f'evidence/{case}.patch.json.gz',out)
    import xml.etree.ElementTree as ET
    with gzip.open(HERE/f'evidence/{case}.patch.json.gz','rt') as f:patch=json.load(f)
    roads=[];connection_sources=set()
    for r in patch['replacements']:
        if r['kind']=='road':roads.extend(e.get('id') for e in ET.fromstring('<root>'+r['text']+'</root>'))
        if r['kind']=='connection':
            connection_sources.update(c.get('from') for c in ET.fromstring('<root>'+r['text']+'</root>') if not c.get('from').startswith(':'))
    actual_hash=content_hash(out)
    if actual_hash!=proof['content_sha256']:raise RuntimeError('Text patch content differs from byte-proved map')
    result=dict(label='PROVISIONAL',status='VERIFIED SOFTWARE TEST gates only; no real traffic exam',case=case,
                source='city page of 29 August 2024, confirmed by requester',source_url='https://hpa.ub.gov.mn/8226.html',lane_arrangement='ASSUMED at crossings',
                input_sha256=digest(args.source),content_sha256=actual_hash,changed_lane_edges=sorted(set(roads)),
                changed_connection_source_edges=proof['changed_connection_source_edges'],junction_connection_source_scope=sorted(connection_sources),unchanged_outside_scope=proof['unchanged_after'])
    save(out.with_suffix(out.suffix+'.json'),result);print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
