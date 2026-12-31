"""Check the frozen city, both pilot recordings and a made-up lock event."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

import build

HERE = Path(__file__).parent
# Entire city data script in the original index.html at 3206136, including its tags.
CITY_HASH = "997570584a76c8d99c3c6a4d42694ef65bb97ac0bbcde44d4fdb205862c756fb"


def test_original_data_and_rebuild(tmp_path):
    build.build(tmp_path, [])
    page = (tmp_path / "index.html").read_bytes()
    start = page.index(build.TAG)
    end = page.index(b"</script>", start) + len(b"</script>")
    assert hashlib.sha256(page[start:end]).hexdigest() == CITY_HASH
    assert page.count(build.TAG) == 1
    for file in tmp_path.iterdir():
        assert file.read_bytes() == (HERE / file.name).read_bytes()


def test_catalogue_matches_recordings():
    manifest = (HERE / "manifest.js").read_text(encoding="utf-8")
    rows = json.loads(manifest.removeprefix(build.PREFIX).rstrip(";\n"))
    assert len(rows) == 3
    for row in rows:
        script = (HERE / row["file"]).read_text()
        packed = base64.b64decode(script.split('"')[-2], validate=True)
        trace = build.make_page.unpack(packed)
        assert build.make_page.check(trace) == []
        meta = trace["meta"]
        assert meta["diagnostic"] is True
        for key in ("place", "lat", "lon", "run_version", "sumo_version", "seed", "share"):
            assert row[key] == meta[key]
        assert row["version"] == trace["version"]
        assert row["seconds"] == meta["step_s"] * meta["n_steps"]


def test_bad_input_leaves_existing_collection_intact(tmp_path):
    out = tmp_path / "map"
    build.build(out, [])
    before = {f.name: f.read_bytes() for f in out.iterdir()}
    new = tmp_path / "new.json"
    new.write_text(json.dumps(made_up_trace()))
    with pytest.raises(FileNotFoundError):
        build.build(out, [new, tmp_path / "absent.json"])
    assert before == {f.name: f.read_bytes() for f in out.iterdir()}


def made_up_trace():
    # One stop interrupted at 60 s, another car stands from step 3 to step 245.
    def car(name, x, start, speeds):
        n = len(speeds)
        return dict(id=name, type="car", length=4, width=2, start=start, x=[x] * n, y=[0] * n,
                    a=[90] * n, v=speeds, l=[0] * n, s=[0] * n)

    return dict(format="ubtrace", version=1,
                meta=dict(title="ASSUMED <sample>", clock_start="08:00", t0=900, step_s=0.5,
                          n_steps=250, facts=[], seed=0, share=0.25),
                lanes=[dict(id="a_0", edge="a", index=0, width=3, shape=[[-20, 0], [20, 0]])],
                junctions=[], crossings=[], links=[], phases=[],
                vehicles=[car("split", 80, 0, [0] * 120 + [5] + [0] * 129),
                          car("long", 0, 3, [4] * 243 + [5] * 4),
                          car("gap", -70, 0, [0] * 120),
                          dict(car("gap#2", -70, 125, [0] * 125), after_teleport=True)])


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("pages")
    build.build(tmp_path / "pilots", [])
    trace = made_up_trace()
    (tmp_path / "standalone.html").write_text(build.make_page.build_page(trace), encoding="utf-8")
    old = tmp_path / "old.json"
    old.write_text(json.dumps(trace))
    trace["meta"]["jams"] = [
        dict(second=10, x=8, y=0, reason="ASSUMED later"),
        dict(second=2.5, x=0, y=0, reason="ASSUMED <first>"),
    ]
    events = tmp_path / "events.json"
    events.write_text(json.dumps(trace))
    trace["meta"].update(diagnostic=False, step_s=0.1, share=0.00001, run_version=0, jams=[
        dict(second=0.15, x=-4, y=3, reason="ASSUMED unmatched point"),
    ])
    point = tmp_path / "point.json"
    point.write_text(json.dumps(trace))
    build.build(tmp_path / "examples", [old, events, old, point])
    (tmp_path / "examples" / "recording-3.js").unlink()
    assert (tmp_path / "pilots/index.html").read_bytes() == (tmp_path / "examples/index.html").read_bytes()
    return tmp_path


def test_node_logic(pages):
    subprocess.run(["node", HERE / "test_logic.js", pages], check=True, timeout=30)


def test_app_in_browser(pages):
    subprocess.run(["node", HERE / "test_app.js", pages], check=True, timeout=50)
