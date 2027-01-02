import xml.etree.ElementTree as E
from split_road import halves,remap


def test_split_positions_and_routes():
    a,b=halves([(0,0),(10,0)],4,10)
    assert a[-1]==b[0]==(4,0)
    root=E.fromstring('<routes><vehicle id="v" depart="3" departPos="7" arrivalPos="9"><route edges="r"/></vehicle><trip id="t" depart="4" from="r" to="z" departPos="2"/></routes>')
    rows=remap(root,{'r':dict(first='r.a',second='r.b',cut=4,length=10)})
    assert root[0].find('route').get('edges')=='r.b'
    assert root[0].get('departPos')=='3.0' and root[0].get('arrivalPos')=='5.0'
    assert root[1].get('from')=='r.a' and root[1].get('depart')=='4'
    assert len(rows)==3


def test_vertex_cut_has_no_zero_length_segment():
    a,b=halves([(0,0),(4,0),(10,0)],4,10)
    assert a==[(0,0),(4,0)] and b==[(4,0),(10,0)]


def test_invalid_and_unresolved_end_positions_refuse():
    import pytest
    m={'r':dict(first='r.a',second='r.b',cut=4,length=10)}
    for value in ['20','random','nan']:
        root=E.fromstring(f'<routes><trip id="v" from="r" to="x" departPos="{value}"/></routes>')
        with pytest.raises(ValueError):remap(root,m)
    root=E.fromstring('<routes><vehicle id="v" route="shared"/></routes>')
    with pytest.raises(ValueError,match='inline'):remap(root,m)
