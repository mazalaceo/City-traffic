"""An observer must not change tomorrow's numerical learning inputs."""
import xml.etree.ElementTree as ET

from counter import execute,sumo_command
from learner_check import equal_xml
from runner import run_sumo
from validate import build_tiny


def test_native_preserves_data_and_global_pipe_precision_changes_edge_speeds(tmp_path):
    net,routes,end = build_tiny(tmp_path/'input')
    plain,native,pipe = (tmp_path/name for name in ('plain','native','pipe'))
    for folder in (plain,native,pipe):
        folder.mkdir()
    execute(sumo_command(net,routes,plain,0,end,300,42,300),plain,0,end,method='plain')
    run_sumo(net,routes,native,0,end,300,42,300)
    for name in ('tripinfo.xml','vehroute.xml','edges.xml'):
        equal_xml(plain/name,native/name)
    execute(sumo_command(net,routes,pipe,0,end,300,42,300),pipe,0,end,method='pipe')
    def speeds(folder):
        return [float(item.get('speed')) for _,item in ET.iterparse(folder/'edges.xml')
                if item.tag=='edge' and item.get('speed') is not None]
    low,high = speeds(plain),speeds(pipe)
    assert len(low)==len(high)
    assert any(a!=b for a,b in zip(low,high))
