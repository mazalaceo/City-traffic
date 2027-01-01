"""Catch overclaims and unrelated patch edits found during review."""
import json
import xml.etree.ElementTree as ET

import pytest
import study
import audit
import report
import resume


@pytest.mark.parametrize('case', study.CASES)
def test_patch_scope_independently_rejects_extra_node(case):
    root = ET.parse(study.EVIDENCE / 'source.local.xml').getroot()
    patch = study.patches(root, study.modify(root, case))
    audit.check_patch_scope(root, patch, case)
    patch[('junction','unrelated')] = '<junction id="unrelated" />'
    with pytest.raises(AssertionError, match='unrelated'):
        audit.check_patch_scope(root, patch, case)


def test_report_withholds_small_sample_and_insufficient_control_claims(tmp_path, monkeypatch):
    evidence = tmp_path / 'evidence'
    evidence.mkdir()
    monkeypatch.setattr(study, 'EVIDENCE', evidence)
    monkeypatch.setattr(study, 'HERE', tmp_path)
    (evidence / 'reproduction.json').write_text(json.dumps(dict(source_positive=1,matched=0)))
    for i,case in enumerate(study.CASES[:-1]):
        (evidence / f'city_{i}.json').write_text(json.dumps(dict(track='D',family=42,day=16,offset=0,case=case)))
    def checkpoint():
        (tmp_path / 'RESULTS.md').write_text('VERIFIED local reproduction: FAIL\n'
            '| D / any unfinished | holds in all tested cases and blocks |\n')
    monkeypatch.setattr(study, 'report', checkpoint)
    report.report()
    text = (tmp_path / 'RESULTS.md').read_text()
    assert 'NOT ESTABLISHED' in text and 'only 1 complete matched blocks' in text
    assert 'holds in all tested' not in text
    assert 'resource handling' not in text


def test_checkpoint_flush_failure_keeps_previous_record(tmp_path, monkeypatch):
    path = tmp_path / 'done.json'
    resume.durable_save(path, {'completed': 1})
    before = path.read_bytes()
    def failed(fd):
        raise OSError('simulated disk failure')
    monkeypatch.setattr(resume.os, 'fsync', failed)
    with pytest.raises(OSError, match='disk failure'):
        resume.durable_save(path, {'completed': 2})
    assert path.read_bytes() == before


def test_checkpoint_records_storage_code_without_mutating_payload(tmp_path):
    path = tmp_path / 'done.json'
    original = {'completed': 1}
    resume.durable_save(path, original)
    saved = json.loads(path.read_text())
    assert original == {'completed': 1}
    assert saved['checkpoint_writer_sha256'] == study.checksum(resume.Path(resume.__file__))
    assert saved['completed'] == 1
    assert not path.with_suffix('.part').exists()
