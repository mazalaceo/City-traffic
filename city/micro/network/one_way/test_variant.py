"""The proposal validator refuses changes before launching a converter."""
import json
import pytest
from variant import build


def source(tmp_path):
    p=tmp_path/'source.xml'
    p.write_text('<net version="1.20">\n    <junction id="A" type="traffic_light" x="0" y="0"/>\n    <junction id="B" type="priority" x="1" y="0"/>\n</net>\n')
    return p


def test_signal_end_needs_approved_programme(tmp_path):
    spec=dict(points=[[0,0],[1,0]],lanes=1,speed=10,ends=[dict(node='A',turns=[]),dict(node='B',turns=[])])
    p=tmp_path/'proposal.json';p.write_text(json.dumps(spec))
    with pytest.raises(ValueError,match='approved light'):
        build(source(tmp_path),p,tmp_path/'out.xml',tmp_path/'work')
    assert not (tmp_path/'out.xml').exists()


def test_invalid_lane_input_is_rejected(tmp_path):
    spec=dict(points=[[0,0],[1,0]],lanes=0,speed=10,ends=[dict(node='A',turns=[]),dict(node='B',turns=[])])
    p=tmp_path/'proposal.json';p.write_text(json.dumps(spec))
    with pytest.raises(ValueError,match='lane count'):
        build(source(tmp_path),p,tmp_path/'out.xml',tmp_path/'work')
