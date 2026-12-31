"""Exercise both widths on the same offline pages as the Node logic test."""
from pathlib import Path
import subprocess


def test_app_in_browser(pages):
    subprocess.run(["node", Path(__file__).with_name("test_app.js"), pages], check=True, timeout=200)   # slow on a busy computer
