"""ASSUMED small XML files check the compressed-network length reader."""

import gzip

from measure_reported import parse_xml


def test_gzip_and_plain_have_the_same_lengths(tmp_path):
    data = b'<net><edge id="a"><lane length="17.31"/></edge></net>'
    plain, packed = tmp_path / "net.xml", tmp_path / "net.xml.gz"
    plain.write_bytes(data)
    packed.write_bytes(gzip.compress(data))
    assert parse_xml(plain).find("edge/lane").get("length") == "17.31"
    assert parse_xml(packed).find("edge/lane").get("length") == "17.31"


def test_open_stream_works_without_name_guessing(tmp_path):
    path = tmp_path / "input"
    path.write_text('<net version="1.20"/>')
    with path.open("rb") as stream:
        assert parse_xml(stream).getroot().get("version") == "1.20"
