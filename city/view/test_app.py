"""Check the frozen city, bundled recordings and synthetic comparisons."""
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
    assert sum(f.stat().st_size for f in tmp_path.iterdir()) < 15_000_000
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
    assert len(rows) == 11
    assert [row["file"] for row in rows] == [f"recording-{i}.js" for i in range(1, 12)]
    assert len({row["schedule_sha256"] for row in rows[3:6]}) == 1
    assert len({row["rule"] for row in rows[3:6]}) == 3
    for row in rows:
        script = (HERE / row["file"]).read_text()
        packed = base64.b64decode(script.split('"')[-2], validate=True)
        trace = build.make_page.unpack(packed)
        assert build.make_page.check(trace) == []
        meta = trace["meta"]
        assert meta["diagnostic"] is True
        for key in ("place", "lat", "lon", "run_version", "sumo_version", "seed", "share"):
            assert row[key] == meta[key]
        if "rule" in row and not row.get("learned"):
            assert len(script.encode()) < 3_000_000
            assert row["rule"] == meta["rule"]
            assert row["schedule_sha256"] == meta["schedule_sha256"]
            assert meta["seed"] == 42 and meta["t0"] == 2460 and meta["n_steps"] == 480
            assert meta["result"]["scheduled"] == 8022
            assert len(meta["waiting_outside"]) == 480
            assert "cars still overlap at this junction" in meta["warning"]
        assert row["version"] == trace["version"]
        assert row["seconds"] == meta["step_s"] * meta["n_steps"]


def test_bad_input_leaves_existing_collection_intact(tmp_path, trace):
    out = tmp_path / "map"
    build.build(out, [])
    before = {f.name: f.read_bytes() for f in out.iterdir()}
    new = tmp_path / "new.json"
    new.write_text(json.dumps(trace))
    with pytest.raises(FileNotFoundError):
        build.build(out, [new, tmp_path / "absent.json"])
    assert before == {f.name: f.read_bytes() for f in out.iterdir()}


def test_node_logic(pages):
    subprocess.run(["node", HERE / "test_logic.js", pages], check=True, timeout=30)


def test_unknowns_from_sources():
    import csv

    places = build.unknowns()
    with (build.MICRO / "evidence/junction_facts.csv").open() as source:
        expected = [(row["place"], row["movement_or_fact"]) for row in csv.DictReader(source)
                    if row["status"] == "UNKNOWN"]
    assert [(p["place"], q["text"]) for p in places for q in p["questions"]] == expected
    assert all(q["settle"] for p in places for q in p["questions"])
    studies = [p["result"] for p in places if p["result"]]
    assert len(studies) == 2
    assert studies[0]["rows"][0][1] == "1,120 - 1,140"
    assert studies[1]["rows"][-1][1] == "2 of 3 seeds"
    assert "CANNOT TELL" in studies[1]["notes"][0]
    assert [p["lon"] for p in places if p["result"]] == [106.89314, 106.90488]
    source = (build.MICRO / "variants/RESULTS.md").read_text()
    for study in studies:
        assert study["heading"] in source and study["intro"] in source
        assert "| | " + " | ".join(study["columns"]) + " |" in source
        for row in study["rows"]:
            assert "| " + " | ".join(row) + " |" in source
        for note in study["notes"]:
            assert note in source.replace("**", "").replace("\n  ", " ")


def test_compare_metadata(trace):
    m = trace["meta"]
    m.update(schedule_sha256="a" * 64, rule="One", waiting_outside=[0] * m["n_steps"])
    assert not build.make_page.check(trace)
    for field, bad in (("schedule_sha256", "a"), ("seed", None), ("rule", " "),
                       ("waiting_outside", [0]), ("waiting_outside", [-1] * m["n_steps"])):
        broken = dict(trace, meta={**m, field: bad})
        with pytest.raises(build.make_page.TraceError, match=field):
            build.make_page.checked_data(broken)


def test_schedule_identity():
    from export_place import fingerprint

    def sample(seed=42, name="v", time=10, source="start", middle="left", target="end"):
        return fingerprint({name: (time, [source, middle, target])}, seed)

    assert sample() == sample(middle="detour")
    assert sample() == sample(time=10.0)
    cars = {"later": (5000, ["a", "b"]), "first": (5, ["x", "y"])}
    assert fingerprint(cars, 42) == fingerprint(dict(reversed(cars.items())), 42)
    assert fingerprint(cars, 42) != fingerprint({"first": cars["first"]}, 42)
    for change in (dict(seed=43), dict(name="u"), dict(time=11), dict(source="a"), dict(target="b")):
        assert sample() != sample(**change)


def test_wrong_run_outputs(tmp_path):
    import gzip
    from export_place import check_sources

    def header(seed):
        return f'<!-- <seed value="{seed}"/><net-file value="one.xml"/> -->'

    (tmp_path / "summary.xml").write_text(header(42))
    lights = tmp_path / "tls_states.xml"
    positions = tmp_path / "fcd.xml.gz"
    lights.write_text(header(42))
    positions.write_bytes(gzip.compress(header(42).encode()))
    check_sources(tmp_path)
    lights.write_text(header(43))
    with pytest.raises(ValueError, match="tls_states"):
        check_sources(tmp_path)
    lights.write_text(header(42))
    positions.write_bytes(gzip.compress(header(42).replace("one", "two").encode()))
    with pytest.raises(ValueError, match="fcd"):
        check_sources(tmp_path)


def test_continuous_stop_must_start_standing(trace):
    car = trace["vehicles"][0]
    car["initial_stand_s"] = 17
    assert not build.make_page.check(trace)
    car["v"][0] = 5
    with pytest.raises(build.make_page.TraceError, match="moving sample"):
        build.make_page.checked_data(trace)


def test_refresh_refuses_mixed_schedules(tmp_path, trace):
    clips = tmp_path / "clips"
    clips.mkdir()
    for case in json.loads((build.MICRO / "variants/place.json").read_text()):
        name = case["name"]
        digest = "b" * 64 if name == "prohibited" else "a" * 64
        trace["meta"].update(seed=42, rule=name, step_s=1, n_steps=480, schedule_sha256=digest)
        (clips / (name + ".json")).write_text(json.dumps(trace))
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="one schedule"):
        build.build(out, [], clips)
    assert not list(out.iterdir())
