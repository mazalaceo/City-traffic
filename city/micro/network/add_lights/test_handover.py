"""ASSUMED small release fixtures; VERIFIED guard behaviour without source data."""
import json
import sys
import pytest
import handover
from common import EVIDENCE, digest


def setup_guard(tmp_path,monkeypatch,complete):
    source=EVIDENCE/'R16.net.xml.gz'
    monkeypatch.setattr(handover,'fresh_audit',lambda:None)
    def put(name,value):
        (tmp_path/name).write_text(json.dumps(value))
    admission=dict(local_matrix_complete=True,admitted=['R16','R43'],
                   sites={sid:dict(admitted=True,place='ASSUMED fixture',timing='UNKNOWN') for sid in ('R16','R43')})
    put('admission.json',admission)
    put('verification.json',dict(passed=True,admission_sha256=digest(tmp_path/'admission.json')))
    put('base.json',dict(usable_base='v25p',matched=False))
    put('base_equivalence.json',dict(passed=True))
    put('city_proofs.json',[dict(base='v25p',passed=True,proof=dict(source_content_sha256=digest(source,True)))])
    put('city_checks.json',dict(complete=complete,passed=False,admitted=['R16','R43']))
    monkeypatch.setattr(handover,'NET',source)
    monkeypatch.setattr(handover,'EVIDENCE',tmp_path)
    monkeypatch.setattr(sys,'argv',['handover.py','--output',str(tmp_path/'result.net.xml.gz')])
    return source


def test_city_guard_withholds_the_whole_set_and_preserves_the_base(tmp_path,monkeypatch):
    source=setup_guard(tmp_path,monkeypatch,True)
    handover.main()
    manifest=json.loads((tmp_path/'v25y_v25p.json').read_text())
    assert manifest['lights']==[]
    assert manifest['city_guard_withheld']==['R16','R43']
    assert all(not v['admitted'] for v in manifest['withheld'].values())
    assert digest(tmp_path/'result.net.xml.gz',True)==digest(source,True)


def test_an_incomplete_city_stage_cannot_be_handed_over(tmp_path,monkeypatch):
    setup_guard(tmp_path,monkeypatch,False)
    with pytest.raises(ValueError,match='incomplete or stale'):
        handover.main()
    assert not (tmp_path/'result.net.xml.gz').exists()


def test_a_stale_live_audit_blocks_even_a_previously_passed_manifest(tmp_path,monkeypatch):
    setup_guard(tmp_path,monkeypatch,True)
    def fail():
        raise ValueError('stale live recorder')
    monkeypatch.setattr(handover,'fresh_audit',fail)
    with pytest.raises(ValueError,match='stale live recorder'):
        handover.main()
    assert not (tmp_path/'result.net.xml.gz').exists()
