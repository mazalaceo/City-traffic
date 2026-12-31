"""Try tap.html in a real browser (test_tap.js), then feed its CSV to measure.py."""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import measure       # noqa: E402


def test_tap_page(tmp_path):
    assert shutil.which("node") and shutil.which("ffmpeg"), "this test needs node (with playwright) and ffmpeg"
    video = str(tmp_path / "small.webm")        # 30 s test picture, 30 pictures a second
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=30",
                    "-t", "30", "-threads", "1", "-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8",
                    "-g", "15", video], check=True)
    page = os.path.join(os.path.dirname(HERE), "tap.html")
    run = subprocess.run(["node", os.path.join(HERE, "test_tap.js"), page, video, str(tmp_path)],
                         capture_output=True, text=True, timeout=120)
    print(run.stdout)
    assert run.returncode == 0, run.stdout + run.stderr

    csv = [line[4:] for line in run.stdout.splitlines() if line.startswith("CSV ")][0]
    meta, taps = measure.read(csv)
    result = measure.measure(taps)
    assert meta["junction"] == "test junction" and result["cycles"] == 1
    assert result["green"]["value"] == 18 and result["yellow"]["value"] == 3 and result["cycle"]["value"] == 26
    assert "TOO FEW" in measure.report("x", meta, result)
