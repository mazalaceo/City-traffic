"""Build the page from a real SUMO test run and try it in a real browser (test_page.js)."""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_sample  # noqa: E402


def test_page_in_a_browser(tmp_path):
    assert shutil.which("node"), "this test needs node with playwright"
    trace, page = tmp_path / "sample.ubtrace.json", tmp_path / "sample.html"
    make_sample.make(str(trace))
    make = os.path.join(os.path.dirname(HERE), "make_page.py")
    subprocess.run([sys.executable, make, str(trace), str(page)], check=True)
    run = subprocess.run(["node", os.path.join(HERE, "test_page.js"), str(page), str(trace), str(tmp_path)],
                         capture_output=True, text=True, timeout=170)
    print(run.stdout)
    assert run.returncode == 0, run.stdout + run.stderr
