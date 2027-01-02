"""VERIFIED fault-only policy regressions; no private schedules or simulation."""
import copy
from analyse import compare


def cases():
    base = dict(fingerprint=dict(routes='same', options={'seed':'42'}, code={'recorder':'same'}),
                collisions=[], overlaps=dict(recorded={'old':dict(pairs=100)}, swept_only={}),
                probe=dict(service={'entry>exit':3}, queued_seconds={'entry>exit':10}),
                metrics=dict(waiting_to_enter_mean_per_scheduled_s=1, delay_on_road_mean_per_scheduled_s=2))
    return base, copy.deepcopy(base), dict(report='R16'), dict(geometry=dict(incoming_lanes={'entry':1}))


def test_more_delay_alone_never_rejects():
    b, a, site, d = cases()
    a['metrics'].update(waiting_to_enter_mean_per_scheduled_s=1000, delay_on_road_mean_per_scheduled_s=2000)
    assert compare(b,a,site,d,{})['passed']


def test_fewer_total_overlaps_cannot_hide_a_new_stream_pair():
    b, a, site, d = cases()
    a['overlaps']['recorded'] = {'old':dict(pairs=1), 'new':dict(pairs=1)}
    c = compare(b,a,site,d,{})
    assert c['fault'] and not c['passed'] and c['new_recorded_overlap_streams'] == ['new']


def test_queued_movement_with_no_discharge_rejects():
    b, a, site, d = cases()
    a['probe']['service'] = {}
    assert compare(b,a,site,d,{})['never_discharged'] == ['entry>exit']
    a['probe']['service'] = {'entry>exit':1}
    assert compare(b,a,site,d,{})['passed']


def test_unknown_collision_context_is_inconclusive_and_cannot_admit():
    b, a, site, d = cases()
    event = dict(lane=':unknown_0_0',collider='one',victim='two',type='junction')
    b['collisions'] = [event]
    a['collisions'] = [event]
    c = compare(b,a,site,d,{v:dict(edges=['unused']) for v in ('one','two')})
    assert c['collision_context_unknown'] and not c['passed'] and not c['fault']


def test_unmatched_seeds_cannot_form_a_comparison():
    import pytest
    b, a, site, d = cases()
    a['fingerprint']['options']['seed'] = '43'
    with pytest.raises(ValueError, match='Unmatched'):
        compare(b,a,site,d,{})


def test_an_unknown_baseline_collision_cannot_prove_a_new_collision(monkeypatch):
    import analyse
    b, a, site, d = cases()
    monkeypatch.setattr(analyse,'collision_streams',lambda r,n,c: {'UNKNOWN':1} if r is b else {'known':1})
    result=compare(b,a,site,d,{})
    assert result['collision_context_unknown'] and not result['passed']
    assert not result['fault'] and not result['new_collision_streams']


def test_an_old_clip_cannot_hide_a_new_nonclip_overlap():
    b, a, site, d = cases()
    b['overlaps']['recorded'] = {'same':dict(pairs=1, clips=1)}
    a['overlaps']['recorded'] = {'same':dict(pairs=1, clips=0)}
    result = compare(b,a,site,d,{})
    assert result['fault'] and not result['passed']
    assert result['new_recorded_overlap_streams'] == []
    assert result['new_nonclip_overlap_streams'] == ['same']
