"""Lossless packing must preserve all bytes and remain readable for checks."""
import gzip
import json
import pytest

from counter import digest,save
from pack import pack
from validate import equal_trips,output_digest


def test_pack_preserves_original_checksums_and_restarts(tmp_path):
    save(tmp_path/'validation.json',dict(passed=True))
    hashes = {}
    for method in ('plain','pipe','libsumo'):
        folder = tmp_path/method
        folder.mkdir()
        for name in ('tripinfo.xml','vehroute.xml'):
            path = folder/name
            path.write_text('<tripinfos><tripinfo id="v" depart="0" duration="10"/></tripinfos>')
            hashes[str(path)] = digest(path)
    pack(tmp_path)
    pack(tmp_path)
    for path,expected in hashes.items():
        assert output_digest(path) == expected
    assert equal_trips(tmp_path/'plain/tripinfo.xml',tmp_path/'libsumo/tripinfo.xml') == 1
    manifest = json.loads((tmp_path/'packed.json').read_text())
    assert len(manifest) == 6

    with gzip.open(tmp_path/'plain/tripinfo.xml.gz','wb') as stream:
        stream.write(b'changed')
    with pytest.raises(ValueError,match='compressed XML changed'):
        pack(tmp_path)
