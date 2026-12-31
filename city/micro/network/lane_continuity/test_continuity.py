from collections import Counter
from types import SimpleNamespace
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from audit import entered, movements
from classify import forced, gap
from compare import difference, loss, by_seed
from patches import write_patch, link, normal_links
from prepare import clips
from survey import group, matches


def test_whole_roads_only():
    wanted = ('a', 'b', 'c', 'd')
    keys = {'a': [wanted]}
    assert not list(matches('a b c de'.split(), keys))
    assert not list(matches('a b d'.split(), keys))
    assert set(matches('a b c d a b c d'.split(), keys)) == {wanted}


def test_sites_join_indirectly_and_sort_by_total():
    rows = [dict(roads=roads, cars=n) for roads, n in
            [('p x q', 8), ('a b c', 5), ('d e f', 4), ('a b e f', 0)]]
    sites = group(rows)
    assert [[r['rank'] for r in group] for group in sites] == [[2, 3, 4], [1]]


def test_chain_and_gate():
    edges = {e: ('u', 'v', 2, length, []) for e, length in zip('abcd', [15, 10, 9, 15])}
    links = {('a', 'b'): [(0, 1)], ('b', 'c'): [(0, 0), (1, 1)], ('c', 'd'): [(0, 0)]}
    assert gap(list('abcd'), links) == ('c', [1], [0])
    assert forced(edges, links) == {'a b c d': 1}
    links['a', 'b'] = [(0, 0)]
    assert not forced(edges, links)


def test_clips_include_return_and_one_edge():
    edges = {'a': ('x', 'inside'), 'b': ('inside', 'y'), 'c': ('y', 'inside')}
    visits = {e: {1} for e in edges}
    assert list(clips('abcbza', visits, {1: {'inside'}}, edges)) == [
        (1, 0, 2), (1, 2, 4), (1, 5, 6)]


def test_keep_turn_without_extra_path(tmp_path):
    net = ET.fromstring('<net><connection from="a" to="b" fromLane="0" toLane="1"/></net>')
    path = tmp_path / 'test.con.xml'
    expected = write_patch(net, [('a', 'b', 1, 0)], path)
    assert expected == Counter({('a', 'b', 0, 0): 1})
    assert [el.tag for el in ET.parse(path).getroot()] == ['delete', 'connection']
    with pytest.raises(ValueError):
        write_patch(net, [('a', 'b', 2, 0)], path)


def test_count_entry_not_just_crossing_stop_line():
    net = SimpleNamespace(lanes={'b_0': {'edge': 'b'}})
    edges = ['a', 'b', 'c']
    assert not list(movements(entered(edges, [1, -1, -1], ':inside', net)))
    assert list(movements(entered(edges, [1, -1, -1], 'b_0', net))) == ['a b']
    assert set(movements(entered(edges, [1, 2, 3], None, net))) == {'a b', 'b c', 'a b c'}


def test_three_seed_threshold():
    assert not loss([10, 9, 11], [7, 10, 10])
    assert loss([10, 9, 11], [7, 10, 9])
    assert loss([0, 0, 1], [0, 0, 0])
    assert not loss([0, 0, 0], [0, 0, 0])
    with pytest.raises(ValueError):
        loss([1], [0])


def test_identity_not_count():
    assert difference([['v1', 'v2']], [['v1', 'v3']]) == [('v1', 'v3')]
    hits = dict(pairs=[['a', 'b']])
    clean = dict(pairs=[])
    assert by_seed(dict(seeds=[hits, clean, clean]), dict(seeds=[clean, hits, clean]), 'pairs') == [
        (43, ('a', 'b'))]


def test_real_patch_round_trip_on_small_net(tmp_path, monkeypatch):
    import gzip
    import subprocess
    from simulate import CHANGES, runfiles
    from trial_copy import copy_net

    node = tmp_path / 'n.nod.xml'
    edge = tmp_path / 'e.edg.xml'
    con = tmp_path / 'c.con.xml'
    node.write_text('<nodes><node id="x" x="0" y="0"/><node id="y" x="50" y="0"/>'
                    '<node id="z" x="100" y="0"/></nodes>')
    edge.write_text('<edges><edge id="a" from="x" to="y"/>'
                    '<edge id="b" from="y" to="z" numLanes="2"/></edges>')
    con.write_text('<connections><connection from="a" to="b" fromLane="0" toLane="1"/></connections>')
    before = tmp_path / 'before.net.xml'
    subprocess.run([runfiles.sumo_binary('netconvert'), '-n', node, '-e', edge, '-x', con,
                    '--no-turnarounds', '-o', before], check=True, timeout=20)
    source, dest = tmp_path / 'source.gz', tmp_path / 'copy.gz'
    source.write_bytes(gzip.compress(before.read_bytes()))
    monkeypatch.setitem(CHANGES, 0, [('a', 'b', 1, 0)])
    copy_net(source, tmp_path, 0, dest)
    with gzip.open(dest) as stream:
        changed = ET.parse(stream).getroot()
    assert list(map(link, normal_links(changed))) == [('a', 'b', 0, 0)]
    orig = ET.parse(before)
    assert list(map(link, normal_links(orig))) == [('a', 'b', 0, 1)]
    for road in ('a', 'b'):
        path = f"edge[@id='{road}']/lane"
        assert [l.attrib for l in orig.findall(path)] == [l.attrib for l in changed.findall(path)]
    with pytest.raises(FileExistsError):
        copy_net(source, tmp_path, 0, dest)
    orig.find("edge[@id='b']/lane").set('speed', '0.1')
    source.write_bytes(gzip.compress(ET.tostring(orig.getroot())))
    failed = tmp_path / 'mismatch.gz'
    with pytest.raises(ValueError, match='Source road'):
        copy_net(source, tmp_path, 0, failed)
    assert not failed.exists()


def test_published_results():
    import csv
    from simulate import CHANGES
    folder = Path(__file__).parent / 'results'

    def rows(name):
        with open(folder / (name + '.csv')) as f:
            return list(csv.DictReader(f))

    scheduled = rows('movements')
    assert len(scheduled) == len({r['roads'] for r in scheduled}) == 298
    assert [int(r['cars']) for r in scheduled] == sorted((int(r['cars']) for r in scheduled), reverse=True)
    sites = {str(s) for s in CHANGES}
    assert {r['site'] for r in scheduled[:10]} | {str(i) for i in range(1, 11)} == sites
    runs = rows('checks')
    assert len(runs) == len(sites) * 6
    for site in sites:
        group = [r for r in runs if r['site'] == site]
        assert {(r['side'], int(r['seed'])) for r in group} == {
            (side, seed) for side in ('before', 'after') for seed in (42, 43, 44)}
        assert len({r['scheduled'] for r in group}) == 1
        assert all(r['accounting'] == 'PASS' and r['teleports'] == '0' for r in group)
    details = json.loads((folder / 'details.json').read_text())
    added = Counter(r['site'] for r in rows('pairs') if r['kind'] == 'pairs' and r['added'] == 'True')
    for site in rows('decisions'):
        info = details[int(site['site']) - 1]
        assert int(site['new_pairs']) == added[site['site']]
        assert int(site['new_locks']) == len(info['new_locks'])
        if site['rule'] == 'PASS':
            assert not (added[site['site']] or info['new_locks'] or info['losses'])
            assert int(site['cleared']) == len(site['targets'].split())


def test_renamed_roads_are_not_lane_evidence():
    from classify import causes
    parts = {'2#0-AddedOffRampEdge': ['2#10'], '3': ['9', '3#1']}
    old = {'3': ('p', 'q', 2, 60, [])}
    roads = ['2#0-AddedOffRampEdge', '3', '3~1']
    edges = dict(zip(roads, [('x', 'p', 1, 20, []), ('p', 'j', 2, 9, []), ('j', 'q', 1, 30, [])]))
    links = {(roads[0], '3'): [(0, 1)], ('3', '3~1'): [(0, 0)]}
    info = causes(roads, edges, old, parts, {'p', 'q'}, links)
    assert info['before_rename'] == '2#10 9 3#1'
    assert info['drop'] == info['split'] == ''
    assert info['uncertain_split'] == '3'
    parts['3'] = ['3#0', '3#1']
    info = causes(roads, edges, old, parts, {'p', 'q'}, links)
    assert info['split_node'] == 'j' and info['drop'] == '3>3~1'
    parts = {'2#0-AddedOffRampEdge': ['2#10']}
    roads = ['a', '2#0-AddedOffRampEdge', 'b']
    links = {('a', roads[1]): [(0, 1)], (roads[1], 'b'): [(0, 0)]}
    edges = {e: ('p', 'q', 2, 9, []) for e in roads}
    assert not causes(roads, edges, {}, parts, set(), links)['ramp']


def test_only_cap_increases(tmp_path):
    from patches import cap_speeds

    def net(j, speed):
        return ET.fromstring(f'<net><edge id=":j_0"><lane id=":j_0_0" speed="{speed}"/></edge>'
                              f'<connection from="a" to="b" fromLane="0" toLane="{j}" via=":j_0_0"/></net>')
    path = tmp_path / 'change.xml'
    base = net(0, 9)
    write_patch(base, [('a', 'b', 0, 1)], path)
    assert not cap_speeds(path, base, net(1, 8))
    assert 'speed' not in ET.parse(path).find('connection').attrib
    assert cap_speeds(path, base, net(1, 10)) == {('a', 'b', 0, 1): 9}
    assert float(ET.parse(path).find('connection').get('speed')) == 9


def test_incomplete_exit_times():
    for times in ([2], [-1, 4], [6, 5]):
        with pytest.raises(ValueError):
            entered(['a', 'b'], times, ':inside', None)


def test_incomplete_accounting_prevents_pass():
    from compare import verdict
    seed = dict(status={'accounting': 'FAIL', 'overlaps': 'PASS', 'gridlock': 'PASS',
                        'stuck cars': 'PASS'}, locks=[], pairs=[], guesses=[])
    control = dict(seeds=[seed] * 3, receiving=[], signals='PASS',
                   service={'status': 'PASS'}, forced={'a b c': 1, 'd b c': 1})
    trial = dict(control, forced={'d b c': 1})
    rows = [dict(rank=1, roads='a b c'), dict(rank=20, roads='d b c')]
    row, info = verdict(1, control, trial, dict(gone=['a b c'], worse=[]), rows, [])
    assert row['rule'] == 'INCONCLUSIVE' and row['adoption'] == 'REJECT'
    assert info['still_forced'] == [20]


def test_missing_or_wrong_seed_fails_closed(tmp_path):
    from audit import check_options
    net = tmp_path / 'net'
    routes = tmp_path / 'routes'
    (tmp_path / 'vehroutes.xml').write_text(
        f'<!-- <net-file value="{net}"/><route-files value="{routes}"/><seed value="99"/> -->')
    with pytest.raises(ValueError, match='unexpected seed'):
        check_options(tmp_path, tmp_path / 'net', tmp_path / 'routes')


def test_published_pairwise_rule():
    import csv
    folder = Path(__file__).parent / 'results'

    def rows(name):
        with open(folder / (name + '.csv')) as f:
            return list(csv.DictReader(f))

    flows = rows('flows')
    runs = rows('checks')
    for r in runs:
        assert int(r['delayed']) <= int(r['entered'])
        assert int(r['scheduled']) == int(r['entered']) + int(r['waiting_outside'])
    for r in rows('links'):
        assert float(r['final_speed']) <= float(r['old_speed'])
        if r['old_lane'] != r['new_lane']:
            assert float(r['final_speed']) == min(float(r['old_speed']), float(r['automatic_speed']))
    for d in rows('decisions'):
        site = d['site']
        ranked = {r['rank']: int(r['cars']) for r in rows('movements') if r['site'] == site}
        visits = [r for r in flows if r['site'] == site]
        assert {r['rank']: int(r['scheduled']) for r in visits if r['rank']} == ranked
        losses = 0
        for r in visits:
            before = sum(int(r[f'b{s}']) for s in (42, 43, 44))
            after = sum(int(r[f'a{s}']) for s in (42, 43, 44))
            losses += before * 9 > after * 10
        assert losses == int(d['losses'])
        if losses or int(d['new_pairs']) or int(d['new_locks']):
            assert d['rule'] == 'REJECT'
        if int(d['worse']) or int(d['lost_feeds']):
            assert d['adoption'] == 'REJECT'


def test_same_ring_in_two_checks_counts_once():
    from compare import distinct_locks
    ring = ['ring', 'a', 'b']
    duplicate = ['stuck', 'ring', 'lane', 'b', 'a']
    other = ['stuck', 'ring', 'lane', 'a', 'c']
    head = ['stuck', 'head', 'lane', 'a']
    assert distinct_locks([duplicate, ring, other, head]) == [ring, other, head]
    assert distinct_locks([duplicate]) == [duplicate]


def test_changed_inputs_and_seed_order(tmp_path):
    from compare import check_inputs
    from hashlib import sha256
    for name in ['cars.rou.xml', 'before.net.xml', 'after.net.xml']:
        (tmp_path / name).write_bytes(b'baseline')
    digest = sha256(b'baseline').hexdigest()
    run = dict(route_hash=digest, net_hash=digest, seeds=[dict(seed=n) for n in (42, 43, 44)])
    check_inputs(tmp_path, run, run)
    with pytest.raises(ValueError, match='seed order'):
        check_inputs(tmp_path, run, dict(run, seeds=run['seeds'][::-1]))
    (tmp_path / 'after.net.xml').write_bytes(b'other')
    with pytest.raises(ValueError, match='Inputs changed'):
        check_inputs(tmp_path, run, run)
