"""Failures must not be accepted as valid counting or durable completion."""
import os
from pathlib import Path

import pytest

from counter import HERE,execute,lifts,save
from validate import equal_trips


def test_failed_output_sync_does_not_publish_completion(tmp_path,monkeypatch):
    output=tmp_path/'stands.jsonl'
    output.write_text('needed output')
    def fail(fd):
        raise OSError('test sync failure')
    monkeypatch.setattr(os,'fsync',fail)
    with pytest.raises(OSError,match='sync failure'):
        save(tmp_path/'api_done.json',{'passed':True})
    assert not (tmp_path/'api_done.json').exists()


def test_syncs_output_before_marker_and_directory_after_rename(tmp_path,monkeypatch):
    (tmp_path/'stands.jsonl').write_text('needed output')
    events=[]
    original_sync=os.fsync
    def sync(fd):
        events.append((os.readlink(f'/proc/self/fd/{fd}'),(tmp_path/'done.json').exists()))
        original_sync(fd)
    monkeypatch.setattr(os,'fsync',sync)
    save(tmp_path/'done.json',{'passed':True})
    assert events[0]==(str(tmp_path/'stands.jsonl'),False)
    assert (str(tmp_path),True) in events
    # the last flushed folder is this project folder, or the run folder when it lies elsewhere
    assert events[-1] in ((str(HERE),True),(str(tmp_path),True))


def test_incomplete_lift_log_rejected(tmp_path):
    path=tmp_path/'sumo.log'
    path.write_text("Teleporting vehicle 'a'; waited too long\n")
    with pytest.raises(ValueError,match='teleport time'):
        lifts(path)


def test_fractional_window_rejected_before_process(tmp_path):
    with pytest.raises(ValueError,match='whole-second'):
        execute(['not-a-program'],tmp_path/'run',.001,301.001)


def test_duplicate_vehicle_evidence_rejected(tmp_path):
    path=tmp_path/'tripinfo.xml'
    path.write_text('<tripinfos><tripinfo id="a"/><tripinfo id="a"/></tripinfos>')
    with pytest.raises(ValueError,match='duplicate XML'):
        equal_trips(path,path)
