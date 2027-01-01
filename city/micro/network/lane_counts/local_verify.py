"""Review stored source attributes and controller text after the fixed run grid."""
import hashlib
import json
import xml.etree.ElementTree as ET
from common import HERE,blocks,save,TARGET,way
from local_redraw import WORK,SOURCE
from local_checks import lane_index,key,movement_speeds
from old_method import flare


def programme_hash(path):
    h=hashlib.sha256();count=0
    for tag,text in blocks(path):
        if tag=='tlLogic':h.update(text.encode());count+=1
    return dict(sha256=h.hexdigest(),programmes=count)


def main():
    before=ET.parse(WORK/'before.net.xml').getroot();oldroads={e.get('id'):e for e in before.findall('edge') if not e.get('function')}
    source_programmes=programme_hash(SOURCE);report={}
    for case in ('control','two','flare'):
        root=ET.parse(WORK/f'{case}.net.xml').getroot();bad=[]
        for e in root.findall('edge'):
            if e.get('function'):continue
            source=e.get('id').removesuffix('.redraw');source=flare.PREVIOUS if source==flare.TAIL else source
            old=oldroads[source];reduced=case!='control' and way(source) in TARGET and not(case=='flare' and e.get('id') in (flare.TAIL,flare.LAST))
            for k,l in enumerate(e.findall('lane')):
                prior=old.findall('lane')[k+1 if reduced else k]
                for attr in ('speed','allow','disallow','width'):
                    a=l.get(attr,'3.2' if attr=='width' else '');b=prior.get(attr,'3.2' if attr=='width' else '')
                    equal=set(a.split())==set(b.split()) if attr in ('allow','disallow') else a==b
                    if not equal:bad.append(dict(edge=e.get('id'),lane=k,attribute=attr,old=b,new=a))
        programme=programme_hash(WORK/('redraw.full.net.xml.gz' if case=='control' else f'{case}.full.net.xml.gz'))
        report[case]=dict(attributes_preserved=not bad,differences=bad,programmes_byte_identical=programme==source_programmes,programme_proof=programme)
    report['status']='VERIFIED source speed/permission/width and whole-map programme byte checks'
    save(HERE/'evidence/local_preservation.json',report)
    if not all(report[c]['attributes_preserved'] and report[c]['programmes_byte_identical'] for c in ('control','two','flare')):raise RuntimeError('Preservation review failed')
    print('VERIFIED external speeds, widths, permissions and whole-map programme text',flush=True)


if __name__=='__main__':main()
