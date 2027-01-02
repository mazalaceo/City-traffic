"""Regression tests for independent review findings; no simulators."""
import json
import pytest
from common import digest
from map_tools import graft_difference,car_checks


def net(path,body):
    path.write_text('<net version="1.20">\n'+body+'</net>\n')
    return path


def test_graft_refuses_missing_requested_change(tmp_path):
    base=net(tmp_path/'base','    <junction id="a" x="0"/>\n')
    new=net(tmp_path/'new','    <junction id="a" x="1"/>\n')
    full=net(tmp_path/'full','    <junction id="b" x="0"/>\n')
    with pytest.raises(ValueError,match='misses'):graft_difference(base,new,full,tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_graft_checks_new_key_collisions(tmp_path):
    base=net(tmp_path/'base','    <junction id="a" x="0"/>\n')
    new=net(tmp_path/'new','    <junction id="a" x="0"/>\n    <junction id="b" x="1"/>\n')
    full=net(tmp_path/'full','    <junction id="a" x="0"/>\n    <junction id="b" x="0"/>\n')
    with pytest.raises(ValueError,match='already exists'):graft_difference(base,new,full,tmp_path/'out')


def test_graft_refuses_to_drop_new_block_type(tmp_path):
    base=net(tmp_path/'base','    <junction id="a" x="0"/>\n')
    new=net(tmp_path/'new','    <junction id="a" x="0"/>\n    <tlLogic id="light"/>\n')
    with pytest.raises(ValueError,match='block type'):graft_difference(base,new,base,tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_distinct_idless_roundabouts_survive_a_graft(tmp_path):
    rings='    <roundabout nodes="a b" edges="ab ba"/>\n    <roundabout nodes="c d" edges="cd dc"/>\n'
    base=net(tmp_path/'base','    <junction id="a" x="0"/>\n'+rings)
    new=net(tmp_path/'new','    <junction id="a" x="1"/>\n'+rings)
    out=tmp_path/'out'
    graft_difference(base,new,base,out)
    assert rings in out.read_text()


def test_single_car_refuses_stale_cache_without_rewriting_input(tmp_path):
    source=tmp_path/'net';source.write_text('new map')
    folder=tmp_path/'cars';out=folder/'0';out.mkdir(parents=True)
    (out/'routes.xml').write_text('original input')
    (out/'verified.json').write_text(json.dumps(dict(signature=dict(net='old map',movement={}))))
    with pytest.raises(ValueError,match='stale'):car_checks(source,[{}],folder)
    assert (out/'routes.xml').read_text()=='original input'


def test_preparation_failure_does_not_publish_partial_trips(tmp_path,monkeypatch):
    import south_area as south
    monkeypatch.setattr(south,'WORK',tmp_path)
    monkeypatch.setattr(south,'SOUTH',tmp_path/'out')
    source=tmp_path/'chief/south';source.mkdir(parents=True)
    for name in ['before.net.xml.gz','wide.net.xml.gz','demand100.xml','demand100.json.gz']:(source/name).write_text('source')
    def interrupted(*args):
        args[2].write_text('partial')
        raise RuntimeError('interrupted')
    monkeypatch.setattr(south,'move',interrupted)
    with pytest.raises(RuntimeError):south.prepare()
    assert not (south.SOUTH/'wide_trips.xml').exists()


def test_graft_cannot_move_the_entire_coordinate_system(tmp_path):
    base=net(tmp_path/'base','    <location netOffset="0,0"/>\n')
    new=net(tmp_path/'new','    <location netOffset="100,100"/>\n')
    with pytest.raises(ValueError,match='metadata'):graft_difference(base,new,base,tmp_path/'out')


def test_input_copy_interruption_is_retryable(tmp_path,monkeypatch):
    import south_area as south
    monkeypatch.setattr(south,'WORK',tmp_path);monkeypatch.setattr(south,'SOUTH',tmp_path/'out')
    source=tmp_path/'chief/south';source.mkdir(parents=True)
    for name in ['before.net.xml.gz','wide.net.xml.gz','demand100.xml','demand100.json.gz']:(source/name).write_text('source')
    real_copy=south.shutil.copyfile
    def interrupted(src,dest):
        dest.write_text('partial');raise RuntimeError('copy interrupted')
    monkeypatch.setattr(south.shutil,'copyfile',interrupted)
    with pytest.raises(RuntimeError):south.prepare()
    assert not (south.SOUTH/'before.net.xml.gz').exists()
    monkeypatch.setattr(south.shutil,'copyfile',real_copy)
    def stop_before_projection(*args):raise RuntimeError('staged')
    monkeypatch.setattr(south,'move',stop_before_projection)
    with pytest.raises(RuntimeError):south.prepare()
    assert (south.SOUTH/'before.net.xml.gz').read_text()=='source'
