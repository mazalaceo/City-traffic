"""Run the learned recordings in a real offline browser at both required widths."""
import os
from pathlib import Path
import subprocess


def test_learned_browser(tmp_path):
    here = Path(__file__).parent
    shots = Path(os.environ.get('SHOTS',str(tmp_path)))
    shots.mkdir(parents=True,exist_ok=True)
    subprocess.run(['node',here/'test_learned_browser.js',here.resolve(),shots.resolve()],check=True,timeout=60)
