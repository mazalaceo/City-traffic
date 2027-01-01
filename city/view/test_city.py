"""Known reason rules, a real tiny SUMO queue and the saved district sample."""
import copy
import gzip
import json
from pathlib import Path
import subprocess
import base64
import hashlib
import xml.etree.ElementTree as ET

import pytest

from city_reasons import cause, chain
from record_city import SUMO_HOME, compile_probe
from verify_city import unpack, supports
from city_codec import encode,decode
from city_map import compact,restore
import build

HERE=Path(__file__).parent


def raw():
    return dict(lane='approach_0',pos=95,speed=0,wait=20,gap=2.5,length=5,end_distance=5,
                leader=['',-1,-1],tls=[],foes=[],links=[],downstream=[],best=[],change=[0,0])


def test_known_evidence_and_ambiguity():
    e=raw()
    assert cause(e)==(0,[])
    e['tls']=[['signal',0,5,'r',100,0]]
    assert cause(e)==(1,['signal',100,0])
    e['leader']=['front',2.5,0]
    assert cause(e)==(2,['front'])
    front=copy.deepcopy(e);front['leader']=['',-1,-1]
    assert chain('back',{'back':e,'front':front})['code']==1
    front['leader']=['back',2.5,0]
    assert chain('back',{'back':e,'front':front})['code']==0
    e=raw();e['foes']=[['other',2,3,8,9,'a','b',True,False]]
    assert cause(e)==(0,[])  # A potential conflict alone establishes nothing.
    e['links']=[['exit',False,False,True,'inside','m']]
    assert cause(e)==(3,['other'])
    e['links'][0][3]=False;e['downstream']=[['tail',1,0]]
    assert cause(e)==(4,['tail'])
    e['links']=[];e['downstream']=[];e['best']=[['approach_0',1,False]]
    assert cause(e)==(0,[])
    e['change']=[8|2|512,0]
    assert cause(e)==(5,[])
    for code,targets in [cause(e)]:
        assert supports(code,e,targets)


def test_lossless_differences_gaps_and_large_coordinates():
    row=(7,322964,730409,-12345,3599,1670,301,50000,450,2)
    other=(7,322964,730400,-12000,1,0,302,50001,451,3)
    frames=[(2,[row]),(4,[]),(6,[other])]
    assert decode(encode(frames))==frames
    with pytest.raises(ValueError):decode(encode(frames)+b'bad')


def test_map_geometry_and_sharing_copy(tmp_path):
    meta=dict(roads=[['road','Гудамж',[[12.3,-4.5],[20.1,0.0]],10,5,'a','b']],
              lanes=[['road_0',0],[':junction_0_0',-1]])
    decoded=restore(compact(meta))
    assert decoded['roads'][0][1:4]==meta['roads'][0][1:4]
    assert decoded['lanes']==[['',0],[':',-1]]
    out=tmp_path/'share';build.build(out,[],city_package=HERE/'city_sample')
    # The sharing copy rehydrates exactly the same frozen city bytes.
    source=(HERE/'index.html').read_bytes();start=source.index(build.TAG)+len(build.TAG)
    expected=source[start:source.index(b'</script>',start)]
    wrapper=(out/'index-data.js').read_text();encoded=wrapper.split('atob("')[1].split('"')[0]
    assert gzip.decompress(base64.b64decode(encoded))==expected
    manifest_wrapper=(out/'manifest.js').read_text()
    manifest_blob=manifest_wrapper.split('atob("')[1].split('"')[0]
    assert json.loads(gzip.decompress(base64.b64decode(manifest_blob)))==json.loads((HERE/'manifest.js').read_text().removeprefix(build.PREFIX).rstrip(';\n'))
    viewer_wrapper=(out/'viewer.html').read_text()
    packed_viewer=viewer_wrapper.split('atob("')[1].split('"')[0]
    assert gzip.decompress(base64.b64decode(packed_viewer))==(HERE/'viewer.html').read_bytes()
    node="""const fs=require('fs'),vm=require('vm'),crypto=require('crypto');
      const el={textContent:''},c=vm.createContext({document:{getElementById:()=>el},TextDecoder,
        Uint8Array,atob:s=>Buffer.from(s,'base64').toString('binary')});
      for(const f of ['inflate.js','index-data.js'])vm.runInContext(fs.readFileSync(process.argv[1]+'/'+f,'utf8'),c);
      JSON.parse(el.textContent);console.log(crypto.createHash('sha256').update(el.textContent).digest('hex'));"""
    result=subprocess.run(['node','-e',node,str(out)],capture_output=True,text=True,check=True,timeout=15)
    assert result.stdout.strip()==hashlib.sha256(expected).hexdigest()
    for file in out.glob('recording-*.js'):
        packed=base64.b64decode(file.read_text().split('"')[-2]);original=base64.b64decode((HERE/file.name).read_text().split('"')[-2])
        assert gzip.decompress(packed)==gzip.decompress(original)
    assert sum(f.stat().st_size for f in out.rglob('*') if f.is_file())<=60_000_000


def test_small_real_red_queue_and_pending(tmp_path):
    # The red never changes. The lane fills and later cars cannot enter.
    (tmp_path/'nodes.xml').write_text('<nodes><node id="a" x="0" y="0"/>'
      '<node id="j" x="90" y="0" type="traffic_light"/>'
      '<node id="b" x="180" y="0"/></nodes>')
    (tmp_path/'edges.xml').write_text('<edges><edge id="in" from="a" to="j" speed="10"/>'
      '<edge id="out" from="j" to="b" speed="10"/></edges>')
    subprocess.run([str(SUMO_HOME/'bin/netconvert'),'-n',str(tmp_path/'nodes.xml'),'-e',str(tmp_path/'edges.xml'),
                    '-o',str(tmp_path/'net.xml')],check=True,capture_output=True,timeout=15)
    root=ET.parse(tmp_path/'net.xml').getroot()
    for phase in root.findall('tlLogic/phase'):phase.set('state','r')
    ET.ElementTree(root).write(tmp_path/'net.xml')
    ids=[f'test{i}' for i in range(40)]
    (tmp_path/'routes.xml').write_text('<routes>'+''.join(
      f'<vehicle id="{id}" depart="{i}"><route edges="in out"/></vehicle>' for i,id in enumerate(ids))+'</routes>')
    (tmp_path/'ids.txt').write_text('\n'.join(ids))
    (tmp_path/'lanes.txt').write_text('\n'.join(l.get('id') for l in root.findall('edge/lane')))
    probe=compile_probe(tmp_path)
    subprocess.run([str(probe),str(tmp_path),'sumo','-n',str(tmp_path/'net.xml'),'-r',str(tmp_path/'routes.xml'),
                    '--end','90','--seed','1','--threads','1','--no-step-log','true'],
                   check=True,capture_output=True,timeout=20)
    with gzip.open(tmp_path/'queries-0.jsonl.gz','rt') as f:
        rows=list(map(json.loads,f))
    counts={cause(e)[0] for row in rows for e in row['cars'].values()}
    assert {1,2}<=counts
    assert any(row['pending'] for row in rows)
    for row in rows:
        for e in row['cars'].values():
            code,target=cause(e)
            assert supports(code,e,target)


def test_sample_and_node():
    sample=HERE/'city_sample'
    assert sum(p.stat().st_size for p in sample.iterdir())<2_000_000
    data=json.loads(unpack(sample/'run.js'))
    assert data['sample'] and data['end']==300
    subprocess.run(['node',str(HERE/'test_city_logic.js'),str(sample)],check=True,timeout=30)
    subprocess.run(['node',str(HERE/'test_city_app.js'),str(sample)],check=True,timeout=30)


def test_city_proof_and_audits():
    proof=json.loads((HERE/'city-proof.json').read_text())
    assert proof['selection']['selected']=='chance2000_19'
    assert proof['selection']['lifts']==14
    assert proof['replay']['all_trip_attributes_match']
    assert proof['replay']['entire_lift_sequence_matches']
    assert proof['audited_cars']>=20
    audits=json.loads((HERE/'city-audit.json').read_text())
    for row in audits:
        for id,e in row['raw'].items():
            code,targets=cause(e)
            assert supports(code,e,targets)


def test_red_stop_line_uses_signal_link():
    from city_lights import red_target
    e=raw();e['tls']=[['signal',3,4,'r',50,0]]
    assert red_target(e,{('signal',3):[[100,0]]})==['signal',100,0]


def test_recorded_new_constraints():
    e=raw();e['next_road']=[['next_0',1,'tail',0]]
    assert cause(e)==(4,['tail'])
    e['next_road'][0][1]=14
    assert cause(e)==(0,[])
    e['stop_state']=2
    assert cause(e)==(7,[])
    e=raw();e['links']=[['exit',False,False,True,'inside','m']]
    e['foes']=[['main',2,25,8,30,'a','b',True,False]];e['leader']=['main',10,5]
    assert cause(e)==(8,['main'])
    e['best']=[['approach_0',1,False]];e['change']=[8|2|512,0];e['beside']=[['side',1,0]]
    assert cause(e)==(5,['side'])
    from city_reasons import observation
    e=raw();e.update(age=12,walkers=1,next_road=[['n',14,'car',0]])
    assert cause(e)==(0,[])
    assert '14.0 m free' in observation(e) and 'walkers' in observation(e) and 'entered' in observation(e)


def test_selected_lane_space_ignores_unreachable_lanes():
    e=raw();e['links']=[['next_0',False,True,True,'inside','m']]
    e['next_road']=[['next_0',-2,'main',2.7],['next_1',41.6,'',-1],['next_2',41.6,'',-1]]
    assert cause(e)==(4,['main'])
    from city_reasons import observation
    assert '0.0 m free' in observation(e)
