"""Rebuild the offline city and viewer with the bundled recordings or with ubtrace JSON files."""
import argparse
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "micro" / "viewer"))
import make_page  # noqa: E402

TAG = b'<script id="data" type="application/json">'
SLOT = b"<!--DATA-->"
PREFIX = "window.recordings = "


def city_page():
    old = (HERE / "index.html").read_bytes()
    template = (HERE / "template.html").read_bytes()
    if old.count(TAG) != 1 or template.count(SLOT) != 1:
        raise ValueError("Expected one city data script and one template slot")
    start = old.index(TAG)
    end = old.index(b"</script>", start) + len(b"</script>")
    return template.replace(SLOT, old[start:end])


def recording(source, file):
    trace = json.loads(source.read_text(encoding="utf-8"))
    # Old pilot files predate the flag. The app's collection is diagnostic.
    if isinstance(trace, dict) and isinstance(trace.get("meta"), dict):
        trace["meta"].setdefault("diagnostic", True)
    data = make_page.checked_data(trace)
    m = trace["meta"]
    row = {key: m.get(key) for key in ("place", "lat", "lon", "run_version", "share", "seed", "sumo_version")}
    row.update(file=file, version=trace["version"], seconds=m["n_steps"] * m["step_s"])
    return row, f'document.getElementById("data").textContent = "{data}";\n'


def write_recordings(folder, sources):
    if sources:
        rows = []
        for i, source in enumerate(sources, 1):
            row, script = recording(source, f"recording-{i}.js")
            (folder / row["file"]).write_text(script, encoding="ascii")
            rows.append(row)
    else:
        manifest = (HERE / "manifest.js").read_text(encoding="utf-8")
        rows = json.loads(manifest.removeprefix(PREFIX).rstrip(";\n"))
        for row in rows:
            file = row["file"]
            if not re.fullmatch(r"recording-[a-z0-9-]+\.js", file):
                raise ValueError(f"Unexpected recording filename: {file}")
            (folder / file).write_bytes((HERE / file).read_bytes())
    return rows


def build(out, sources):
    page = city_page()
    viewer = make_page.render("Vehicle simulation", "")
    out.mkdir(parents=True, exist_ok=True)
    # A bad input must not replace a clip under the previous manifest.
    with TemporaryDirectory(dir=out) as temp:
        folder = Path(temp)
        rows = write_recordings(folder, sources)
        listing = json.dumps(rows, ensure_ascii=False, indent=2)
        (folder / "manifest.js").write_text(PREFIX + listing + ";\n", encoding="utf-8")
        (folder / "viewer.html").write_text(viewer, encoding="utf-8")
        (folder / "index.html").write_bytes(page)
        for file in folder.iterdir():
            file.replace(out / file.name)
    print(f"Wrote {out / 'index.html'}, viewer.html, manifest.js and {len(rows)} recordings")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("traces", type=Path, nargs="*")
    args = parser.parse_args()
    try:
        build(args.folder, args.traces)
    except (ValueError, OSError, make_page.TraceError) as error:
        parser.error(str(error))
