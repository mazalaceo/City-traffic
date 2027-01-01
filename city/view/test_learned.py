"""Selection and shipped learned recording evidence, without starting SUMO."""
import base64
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from build import PREFIX, make_page
from export_learned import PLACES, choose, lifts, options, trip_rows

HERE = Path(__file__).parent


def test_log_selection_is_fixed_before_pictures(tmp_path):
    net = ET.Element('net')
    for _,_,keys in PLACES:
        for key in keys:
            ET.SubElement(net,'edge',id='road'+key,to=key)
    cohort = tmp_path/'N_s42'
    for i in range(15):
        run = cohort/f'chance{i:02}_16'
        run.mkdir(parents=True)
        log = []
        for _,_,keys in PLACES:
            for j in range(i if i else 0):
                log.append(f"Warning: Teleporting vehicle 'v{j}'; waited too long (jam), lane=':cluster_{keys[0]}_other_1_0', time={1000+j}.00.")
        (run/'sumo.log').write_text('\n'.join(log))
        (run/'tripinfo.xml').write_text('<!-- <sumoConfiguration><time><end value="5399"/></time></sumoConfiguration> -->')
    clips,census = choose(tmp_path,net)
    assert len(clips) == 5
    assert all(c['jammed'] == 14 and c['total'] == 15 for c in clips)
    assert [c['run'] for c in clips] == ['chance07_16','chance07_16','chance00_16','chance07_16','chance00_16']
    assert all((c['start'],c['stop']) == (400,1120) for c in clips)
    assert all(r['jammed'] == 14 for r in census.values())
    (cohort/'chance00_16'/'sumo.log').unlink()
    with pytest.raises(FileNotFoundError):
        choose(tmp_path,net)


def test_original_header_and_lift_precision(tmp_path):
    log = tmp_path/'sumo.log'
    log.write_text("Warning: Teleporting vehicle 'car#1'; waited too long (yield), lane=':cluster_a_b_1_0', time=2029.00.\nWarning: Vehicle 'car#1' ends teleporting on edge 'a', time=2030.00.")
    assert lifts(log) == [dict(id='car#1',reason='waited too long (yield)',lane=':cluster_a_b_1_0',time=2029.0)]
    path = tmp_path/'tripinfo.xml'
    path.write_text('<!-- <sumoConfiguration><random_number><seed value="42"/></random_number></sumoConfiguration> --><tripinfos><tripinfo id="v" depart="1" devices="fcd_v"/></tripinfos>')
    assert options(path).find('random_number/seed').get('value') == '42'
    assert trip_rows(path) == {'v':{'id':'v','depart':'1'}}


def test_new_recordings_and_pair_refusal():
    rows = json.loads((HERE/'manifest.js').read_text().removeprefix(PREFIX).rstrip(';\n'))
    learned = [r for r in rows if r.get('learned')]
    assert len(learned) == 5
    census = json.loads((HERE/'learned-selection.json').read_text())['census']
    assert {k:v['jammed'] for k,v in census.items()} == {'chingeltei':15,'sambuu':3,'zaluuchuud':6}
    for row in learned:
        raw = (HERE/row['file']).read_bytes()
        assert len(raw) < 3_000_000
        trace = make_page.unpack(base64.b64decode(raw.decode().split('"')[-2]))
        assert make_page.check(trace) == []
        m = trace['meta']
        assert m['diagnostic'] and m['share'] == .3 and m['n_steps'] == 720 and m['step_s'] == 1
        assert m['warning'] == 'UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic'
        assert m['run_version'] == 'v25p · not accepted'
        assert m['context'] == row['context'] and m['description'] == row['description']
        if m['learned']['mood'] == 'jam':
            assert m['jams']
        else:
            assert not m['jams']
        for event in m['jams']:
            assert event['second'] + 1 == event['lift_second']
            assert event['vehicle'] in event['reason'] and 'stood still for 5 minutes' in event['reason']
    for slug in ('sambuu','zaluuchuud'):
        pair = [r for r in learned if r['learned']['slug'] == slug]
        assert pair[0]['seed'] != pair[1]['seed']
        assert pair[0]['schedule_sha256'] != pair[1]['schedule_sha256']
        assert pair[0]['learned']['start'] == pair[1]['learned']['start']


def test_shared_replay_keeps_each_places_own_lights(tmp_path):
    import gzip
    from export_learned import export_clip

    net = ET.fromstring('<net><location netOffset="0,0" projParameter="+proj=utm +zone=48 +datum=WGS84 +units=m +no_defs"/><tlLogic id="other"><phase state="rr"/></tlLogic><tlLogic id="local"><phase state="G"/></tlLogic></net>')
    net_path = tmp_path/'net.xml.gz'
    net_path.write_bytes(gzip.compress(ET.tostring(net)))
    routes = tmp_path/'routes.xml'
    routes.write_text('<routes><vehicle id="v" depart="0"><route edges="a b"/></vehicle></routes>')
    (tmp_path/'sumo.log').write_text('')
    with gzip.open(tmp_path/'fcd.xml.gz','wt') as f:
        f.write('<fcd-export>'+''.join(f'<timestep time="{t}"/>' for t in range(720))+'</fcd-export>')
    lights = '<tlsStates>'+''.join(f'<tlsState time="{t}" id="other" state="rr"/><tlsState time="{t}" id="local" state="G"/>' for t in range(720))+'</tlsStates>'
    (tmp_path/'lights.xml').write_text(lights)
    clip = dict(slug='sambuu',mood='calm',place='ASSUMED sample',run='sample',
                keys=['a'],start=0,stop=720,jammed=3,total=15)
    trace = dict(lanes=[dict(id='a_0',edge='a',index=0,width=3.2,shape=[[0,0],[10,0]])],
                 junctions=[],crossings=[],links=[dict(i=0,**{'from':'a_0'},to='a_0',dir='s',x=10,y=0)],phases=[])
    target = tmp_path/'clip.json'
    export_clip(clip,trace,(500000,5300000),tmp_path,routes,42,net_path,net,target,['local'])
    assert json.loads(target.read_text())['phases'] == [[0,'G']]


def test_cached_replay_still_refuses_changed_lifts_and_trips(tmp_path, monkeypatch):
    from export_learned import replay

    run = 'chance1000_16'
    source = tmp_path/'data'/'N_s42'/run
    source.mkdir(parents=True)
    work = tmp_path/'work'
    out = work/run
    out.mkdir(parents=True)
    config = '<sumoConfiguration><time><begin value="0"/><end value="5399"/></time><processing><time-to-teleport value="300"/></processing><random_number><seed value="43016"/></random_number></sumoConfiguration>'
    trip = '<tripinfos><tripinfo id="v" depart="1" arrival="100"/></tripinfos>'
    (source/'tripinfo.xml').write_text('<!-- '+config+' -->'+trip)
    original_log = "Teleporting vehicle 'v'; waited too long (jam), lane='a_0', time=300.00."
    (source/'sumo.log').write_text(original_log)
    (out/'sumo.log').write_text(original_log.replace('300.00','301.00'))
    (out/'tripinfo.xml').write_text(trip)
    (out/'verified.json').write_text('{"seconds": 1}')
    def no_new_simulation(*args, **kwargs):
        pytest.fail('the saved replay should be checked without starting another simulation')
    monkeypatch.setattr('export_learned.subprocess.run',no_new_simulation)
    with pytest.raises(ValueError,match='lift mismatch'):
        replay(tmp_path/'data',tmp_path/'net.xml.gz',work,run,{'a'},[])
    (out/'sumo.log').write_text(original_log)
    (out/'tripinfo.xml').write_text(trip.replace('arrival="100"','arrival="101"'))
    with pytest.raises(ValueError,match='trip outcomes mismatch'):
        replay(tmp_path/'data',tmp_path/'net.xml.gz',work,run,{'a'},[])


def test_recorded_sources_reject_wrong_settings_and_input_bytes(tmp_path):
    import gzip
    import hashlib
    from export_learned import check_recorded_sources

    original = tmp_path/'original'
    replay = tmp_path/'replay'
    original.mkdir()
    replay.mkdir()
    net, routes = tmp_path/'net.xml.gz', tmp_path/'routes.xml'
    net.write_bytes(b'fixed map')
    routes.write_text('fixed trips')
    def config(seed, threads=''):
        return (f'<sumoConfiguration><input><net-file value="{net}"/>'
                f'<route-files value="{routes}"/></input><time><begin value="0"/>'
                '<end value="5399"/></time><processing>'+threads+
                '<time-to-teleport value="300"/></processing>'
                f'<random_number><seed value="{seed}"/></random_number></sumoConfiguration>')
    source = config(42)
    saved = config(42,'<threads value="1"/>')
    (original/'tripinfo.xml').write_text('<!-- '+source+' -->')
    (replay/'tripinfo.xml').write_text('<!-- '+saved+' -->')
    positions = replay/'fcd.xml.gz'
    positions.write_bytes(gzip.compress(('<!-- '+saved+' -->').encode()))
    proof = {'net_sha256':hashlib.sha256(net.read_bytes()).hexdigest(),
             'routes_sha256':hashlib.sha256(routes.read_bytes()).hexdigest()}
    (replay/'verified.json').write_text(json.dumps(proof))
    check_recorded_sources(replay,original,net,routes)
    positions.write_bytes(gzip.compress(('<!-- '+saved.replace('value="42"','value="43"')+' -->').encode()))
    with pytest.raises(ValueError,match='position output configuration'):
        check_recorded_sources(replay,original,net,routes)
    positions.write_bytes(gzip.compress(('<!-- '+saved+' -->').encode()))
    (replay/'tripinfo.xml').write_text('<!-- '+saved.replace('value="42"','value="43"')+' -->')
    with pytest.raises(ValueError,match='behaviour options'):
        check_recorded_sources(replay,original,net,routes)
    (replay/'tripinfo.xml').write_text('<!-- '+saved+' -->')
    (replay/'verified.json').write_text('{}')
    with pytest.raises(ValueError,match='cached input hash missing'):
        check_recorded_sources(replay,original,net,routes)
    (replay/'verified.json').write_text(json.dumps(proof))
    net.write_bytes(b'changed map')
    with pytest.raises(ValueError,match='cached input bytes'):
        check_recorded_sources(replay,original,net,routes)


@pytest.mark.parametrize('field',['lanes','junctions','crossings','links'])
def test_missing_geometry_cannot_pass(field):
    from verify_learned import check_drawing

    drawing = {key:[{'id':key}] for key in ('lanes','junctions','crossings','links')}
    check_drawing(drawing,drawing)
    broken = {**drawing,field:[]}
    with pytest.raises(ValueError,match=field):
        check_drawing(broken,drawing)
