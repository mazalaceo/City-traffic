"""Apply passing local drawings to the exact supplied file, keeping outside bytes."""
import argparse
import copy
import gzip
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from common import HERE,digest,save
from local_checks import splice,outside_digest
from old_method import flare


def content_hash(path):
    h=hashlib.sha256()
    with gzip.open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def passing_cases(verdict):
    expected={(d,s) for d in ('D_s42','N_s42') for s in (42016,45016)}
    return [c for c in ('two','flare') if {(r['demand'],r['first_seed']) for r in verdict['groups'] if r['case']==c}==expected and all(r['passed'] for r in verdict['groups'] if r['case']==c)]


def deliver(source,folder):
    source=Path(source);folder=Path(folder)
    verdict=json.loads((HERE/'evidence/local_candidate_verdict.json').read_text())
    cases=passing_cases(verdict)
    if not cases:raise RuntimeError('Neither drawing passes; no handover')
    with gzip.open(HERE/'evidence/local_area.json.gz','rt') as f:base=json.load(f)
    if digest(source)!=base['source_sha256']:raise ValueError('The supplied map differs from the checked source')
    folder.mkdir(parents=True,exist_ok=True);results=[]
    for case in cases:
        with gzip.open(HERE/f'evidence/local_{case}_area.xml.gz','rb') as f:root=ET.parse(f).getroot()
        area=copy.deepcopy(base)
        if case=='flare':area['core'].append(flare.NODE);area['extra_roads']=[flare.TAIL]
        out=folder/('v25l_flare.net.xml.gz' if case=='flare' else 'v25l.net.xml.gz')
        if out.resolve()==source.resolve():raise ValueError('Output must not overwrite the supplied map')
        splice(area,root,source,out)
        a=outside_digest(source,area);b=outside_digest(out,area)
        if a['sha256']!=b['sha256'] or a['bytes']!=b['bytes']:raise RuntimeError('Outside bytes differ')
        record=dict(label='PROVISIONAL',case=case,source='City page hpa.ub.gov.mn/8226.html, 29 August 2024; quotation confirmed by requester',crossing_lane_arrangement='ASSUMED',source_sha256=base['source_sha256'],sha256_xml=content_hash(out),sha256_gzip=digest(out),outside_sha256=a['sha256'],changed_roads=f'local_{case}_changed_roads.csv',output=out.name,scope='SOFTWARE TEST; not validated traffic in Ulaanbaatar')
        save(out.with_suffix('.json'),record);results.append(record)
        print(out.name,record['sha256_xml'],flush=True)
    save(HERE/'evidence/local_delivery.json',results)
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source',required=True);parser.add_argument('--out-dir',required=True)
    args=parser.parse_args();deliver(args.source,args.out_dir)
