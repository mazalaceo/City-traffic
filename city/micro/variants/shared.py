"""Existing project tools used by the variants."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

MICRO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MICRO / "checks"))
sys.path.append(str(MICRO / "network/junction_repair"))
import run_checks as checks
import runfiles
import compare


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    with runfiles.open_text(path) as f:
        return ET.parse(f).getroot()


def write(root, path):
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8")
