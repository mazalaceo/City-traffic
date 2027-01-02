"""The joining tool must notice lost and new ways through a pair of crossings."""
import pytest
from join_pair import join, ways_through


def parts(turns):
    E = [('edge', f'<edge id="{i}" from="{a}" to="{b}">') for i, a, b in (('in', 'x', 'P'), ('mid', 'P', 'Q'), ('back', 'Q', 'P'), ('out', 'Q', 'y'), ('side', 'P', 'z'))]
    return E + [('connection', f'<connection from="{a}" to="{b}" fromLane="0" toLane="0"/>') for a, b in turns]


def test_way_over_the_short_piece_counts():
    assert ways_through(parts([('in', 'mid'), ('mid', 'out'), ('in', 'side')]), {'P', 'Q'}) == {('in', 'out'), ('in', 'side')}


def test_forbidden_turn_after_the_short_piece_is_seen():
    assert ways_through(parts([('in', 'mid'), ('in', 'side')]), {'P', 'Q'}) == {('in', 'side')}


def test_circle_inside_the_pair_ends():
    assert ways_through(parts([('in', 'mid'), ('mid', 'back'), ('back', 'mid'), ('back', 'side')]), {'P', 'Q'}) == {('in', 'side')}


def test_light_is_refused(tmp_path):
    p = tmp_path / 'n.net.xml'
    p.write_text('<net version="1.20">\n    <junction id="P" type="traffic_light" x="0" y="0">\n    </junction>\n    <junction id="Q" type="priority" x="9" y="0">\n    </junction>\n</net>\n')
    with pytest.raises(ValueError, match='light'): join(p, ['P', 'Q'], 'PQ', tmp_path / 'o.xml', tmp_path / 'w')
