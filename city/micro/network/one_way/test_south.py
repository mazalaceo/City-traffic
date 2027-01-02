from south_diagnostics import cycles


def test_wait_cycles_exclude_tails_and_do_not_repeat():
    found=cycles({'tail':'a','a':'b','b':'c','c':'a','free':'outside'})
    assert len(found)==1 and set(found[0])=={'a','b','c'}


def test_snapshot_and_stop_start_after_motion(tmp_path):
    import gzip,json,xml.etree.ElementTree as E
    from south_diagnostics import diagnose
    net=tmp_path/'net.xml';net.write_text('<net><edge id="r" from="a" to="b"><lane id="r_0" shape="0,0 100,0" length="100"/></edge></net>')
    (tmp_path/'routes.rou.xml').write_text('<routes><vehicle id="v"><route edges="r"/></vehicle></routes>')
    (tmp_path/'command.json').write_text(json.dumps(['sumo','--end','301']))
    with gzip.open(tmp_path/'fcd.xml.gz','wt') as f:
        f.write('<fcd-export>')
        for t in range(301):f.write(f'<timestep time="{t}"><vehicle id="v" lane="r_0" x="10" y="0" speed="{1 if t==0 else 0}"/></timestep>')
        f.write('</fcd-export>')
    diagnose(tmp_path,tmp_path,net)
    with gzip.open(tmp_path/'lockups.json.gz','rt') as f:d=json.load(f)
    assert d['final_standing'][0]['stopped_since']==1
    assert d['final_standing'][0]['stopped_s']==300
    assert E.parse(tmp_path/'final.xml').getroot().get('time')=='300'


def test_archived_morning_detects_false_standing_count():
    import csv,gzip,json,copy,pytest
    from common import WORK
    from south_report import verify_morning
    folder=WORK/'south/evaluation/wide_7210'
    if not folder.exists():pytest.skip('needs the recorded mornings in work/one_way (not published)')
    result=json.loads((folder/'done.json').read_text())
    with gzip.open(folder/'cars.csv.gz','rt') as f:cars=list(csv.DictReader(f))
    verify_morning(folder,result,cars)
    bad=copy.deepcopy(result);bad['stood300']=0
    with pytest.raises(AssertionError):verify_morning(folder,bad,cars)
