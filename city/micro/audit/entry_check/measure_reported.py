"""Read gzip network lengths for the original full-map, local-demand study."""

import gzip
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import measure_runs

PARSE_XML = ET.parse


def parse_xml(source, *args, **kwargs):
    if isinstance(source, (str, Path)) and str(source).endswith(".gz"):
        with gzip.open(source, "rb") as stream:
            return PARSE_XML(stream, *args, **kwargs)
    return PARSE_XML(source, *args, **kwargs)


if __name__ == "__main__":
    for job in json.loads(Path(sys.argv[2]).read_text()):
        if job["gzip_reader_sha256"] != measure_runs.digest(__file__):
            raise ValueError("Gzip length reader changed")
    ET.parse = parse_xml
    measure_runs.main()
