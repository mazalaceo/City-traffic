"""Strict offline phone/laptop test, also runnable directly by the reviewer."""
from pathlib import Path
import subprocess


def test_district_in_browser():
    here=Path(__file__).parent
    subprocess.run(['node',str(here/'test_city_browser.js'),str(here/'city_sample')],
                   check=True,timeout=55)
