"""One car at a time on every local path. SOFTWARE TEST, not street service."""
import csv
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import study


@pytest.fixture(scope='module')
def probe(tmp_path_factory):
    import sumo
    folder = tmp_path_factory.mktemp('probe')
    root = Path(sumo.SUMO_HOME)
    deps = root.parent / 'sumo_data/.libs'
    command = ['g++', '-std=c++17', '-O1', '-I' + str(root / 'include'),
               str(study.MICRO / 'network/short_links/isolate.cpp'),
               '-L' + str(root / 'lib64'), '-lsumocpp', '-lz',
               '-Wl,-rpath,' + str(root / 'lib64'), '-Wl,-rpath,' + str(deps),
               '-Wl,--disable-new-dtags', '-o', str(folder / 'probe')]
    subprocess.run(command, capture_output=True, text=True, check=True, timeout=30)
    return folder / 'probe'


@pytest.mark.parametrize('case', study.CASES[:-1])
def test_every_surviving_path_alone(case, probe, tmp_path):
    import xml.etree.ElementTree as ET
    source = ET.parse(study.EVIDENCE / 'source.local.xml').getroot()
    original = tmp_path / 'original.xml'
    study.write_xml(original, source)
    netfile = tmp_path / 'net.xml'
    study.write_xml(netfile, study.modify(source, case))
    before = study.Network(original).paths(study.NODES)
    paths = study.Network(netfile).paths(study.NODES)
    allowed = [p for p in before if not (case.startswith('BAN_') and
               study.TURN in list(zip(p['edges'], p['edges'][1:])))]
    assert paths == allowed
    schedule = tmp_path / 'paths.txt'
    schedule.write_text(''.join(f"p{i} {p['start_lane']} {' '.join(p['edges'])}\n" for i,p in enumerate(paths)))
    for seed in (42, 7, 1042):
        out = tmp_path / str(seed)
        out.mkdir()
        command = [str(probe), str(netfile), str(schedule), str(out), str(seed)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        assert result.returncode == 0, result.stderr[-2000:]
        with (out / 'paths.csv').open() as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == len(paths)
        assert all(r['entered'] == r['finished'] == '1' and r['lifts'] == r['collisions'] == '0'
                   and int(r['longest_stop_s']) < 300 for r in rows), rows
