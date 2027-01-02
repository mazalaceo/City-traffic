"""A tiny made-up junction: after the removal all other pairs of paths must keep exactly their old right of way."""
import re, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from remove_turn import remove  # noqa: E402

PATHS = [('a', 'x', ':J_0_0'), ('b', 'x', ':J_1_0'), ('b', 'y', ':J_2_0'), ('c', 'y', ':J_3_0')]
RESPONSE = ['0000', '1001', '0001', '0110']; FOES = ['0110', '1101', '1011', '0110']


def net(light=''):
    edges = ''.join(f'    <edge id="{v[:-2]}" function="internal">\n        <lane id="{v}"/>\n    </edge>\n' for _, _, v in PATHS)
    rows = ''.join(f'        <request index="{i}" response="{r}" foes="{f}" cont="0" />\n' for i, (r, f) in enumerate(zip(RESPONSE, FOES)))
    lanes = ' '.join(v for _, _, v in PATHS)
    return ('<net>\n' + edges + f'    <junction id="J" type="priority" incLanes="a_0 b_0 c_0" intLanes="{lanes}" shape="0,0">\n{rows}    </junction>\n'
            + f'    <junction id=":J_9_0" type="internal" incLanes="a_0 :J_1_0" intLanes=":J_1_0 :J_2_0 :J_10_0" />\n'
            + ''.join(f'    <connection from="{a}" to="{b}" fromLane="0" toLane="0" via="{v}"{light} dir="s" state="m" />\n' for a, b, v in PATHS)
            + ''.join(f'    <connection from="{v[:-2]}" to="{b}" fromLane="0" toLane="0" dir="s" state="M" />\n' for a, b, v in PATHS) + '</net>\n')


def pairs(text):
    """(path, other path) -> must it give way, do they cross; names instead of numbers, so renumbering cannot hide a mistake."""
    lanes = re.search(r'<junction id="J" .*?intLanes="([^"]*)"', text)[1].split()
    rows = re.findall(r'index="(\d+)" response="([01]+)" foes="([01]+)"', text); assert len(rows) == len(lanes)
    assert all(len(r) == len(f) == len(lanes) for _, r, f in rows)
    return {(lanes[int(i)], lanes[k]): (r[-1 - k], f[-1 - k]) for i, r, f in rows for k in range(len(lanes))}


@pytest.mark.parametrize('start,end,via', PATHS)
def test_every_other_pair_keeps_its_right_of_way(start, end, via):
    before, after = pairs(net()), pairs(remove(net(), start, end))
    assert after == {k: v for k, v in before.items() if via not in k}


def test_nothing_is_left_of_the_path_and_the_rest_is_untouched():
    old, new = net(), remove(net(), 'b', 'x')
    assert ':J_1' not in new.replace(':J_10_0', '') and ':J_10_0' in new      # a similar name must survive
    kept = [l for l in old.split('\n') if 'J_1_0' not in l and 'request' not in l and ':J_1"' not in l]
    assert [l for l in new.split('\n') if 'request' not in l and 'intLanes' not in l] == [l for i, l in enumerate(kept) if not (l == '    </edge>' and kept[i - 1] == '    </edge>')]


def test_it_refuses_what_it_cannot_do():
    with pytest.raises(ValueError): remove(net(), 'a', 'y')                   # no such turn
    with pytest.raises(ValueError): remove(net(' tl="L" linkIndex="0"'), 'a', 'x')


def waiting(text):
    """The same junction, but the path b -> y waits in the middle: J_7 first, then the waiting place, then J_2."""
    text = text.replace('<connection from="b" to="y" fromLane="0" toLane="0" via=":J_2_0"', '<connection from="b" to="y" fromLane="0" toLane="0" via=":J_7_0"')
    text = text.replace('    <junction id="J"', '    <edge id=":J_7" function="internal">\n        <lane id=":J_7_0"/>\n    </edge>\n    <junction id="J"', 1)
    text = text.replace('    <junction id=":J_9_0"', '    <junction id=":J_2_0" type="internal" incLanes=":J_7_0 a_0" intLanes=":J_1_0" />\n    <junction id=":J_9_0"', 1)
    return text.replace('</net>', '    <connection from=":J_7" to="y" fromLane="0" toLane="0" via=":J_2_0" dir="l" state="m" />\n</net>')


def test_a_turn_with_a_waiting_place_leaves_the_same_map_as_one_without():
    assert waiting(net()) != net() and remove(waiting(net()), 'b', 'y') == remove(net(), 'b', 'y')


def test_removing_another_turn_keeps_the_waiting_place():
    new = remove(waiting(net()), 'a', 'x')
    assert ':J_7_0' in new and '<junction id=":J_2_0" type="internal"' in new
