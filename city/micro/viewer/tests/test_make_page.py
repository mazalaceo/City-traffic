"""Tests for make_page.py: helpful errors, and every number survives the packing exactly."""
import base64
import copy
import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import make_page  # noqa: E402
import make_sample  # noqa: E402


@pytest.fixture(scope="module")
def trace(tmp_path_factory):
    """A real SUMO run of the made-up junction."""
    out = tmp_path_factory.mktemp("sample") / "sample.ubtrace.json"
    return make_sample.make(str(out))


def small():
    """A tiny hand-written file, only for testing the checks and the packing."""
    car = {"id": "c1", "type": "car", "length": 4.5, "width": 1.8, "from": "Энх тайваны өргөн чөлөө", "to": "b",
           "start": 1, "x": [10, 25, -7], "y": [0, 0, 100000], "a": [359.99, 0.0, 93.45], "v": [0, 13.5, 1],
           "l": [0, 0, 0], "s": [0, 8, 10]}
    return {"format": "ubtrace", "version": 1,
            "meta": {"title": "Ө <test> & more", "step_s": 0.5, "n_steps": 10, "clock_start": "08:00", "facts": [
                {"status": "ASSUMED", "text": "Энх тайваны өргөн чөлөө </script>", "source": "test"}]},
            "lanes": [{"id": "a_0", "edge": "a", "index": 0, "width": 3.2, "internal": False,
                       "shape": [[0, 0], [10.5, 0]]}],
            "junctions": [], "crossings": [], "links": [], "phases": [[0, ""]], "vehicles": [car]}


def test_sample_survives_packing_exactly(trace):
    assert trace["vehicles"], "the simulation made no cars"
    assert make_page.check(trace) == []
    restored = make_page.unpack(make_page.pack(trace))
    assert restored == trace
    assert make_page.check(restored) == []


def test_awkward_numbers_survive_exactly():
    t = small()
    t["vehicles"][0]["v"] = [0.1 + 0.2, 1e-9, 2.0]  # cannot be stored as scaled whole numbers
    assert make_page.unpack(make_page.pack(t)) == t


def test_page_is_one_offline_file(trace):
    page = make_page.build_page(trace)
    assert not re.search(r"<(script|link|img)[^>]+(src|href)\s*=", page)
    assert "http://" not in page and "https://" not in page
    assert "{{" not in page
    assert "Simulation output, not yet checked against video" in page
    data = re.search(r'id="data">([A-Za-z0-9+/=]+)</script>', page).group(1)
    assert make_page.unpack(base64.b64decode(data)) == trace


def test_text_from_the_recording_cannot_break_the_page():
    page = make_page.build_page(small())
    assert "<title>Ө &lt;test&gt; &amp; more</title>" in page
    assert page.count("</script>") == 3  # the three of the template, none from the recording


@pytest.mark.parametrize("change, words", [
    (lambda t: t.update(format="other"), "not a ubtrace file"),
    (lambda t: t.update(version=2), "version 1"),
    (lambda t: t.pop("lanes"), '"lanes" is missing'),
    (lambda t: t["meta"].update(step_s=0), "step_s"),
    (lambda t: t["meta"].update(clock_start="eight"), "clock_start"),
    (lambda t: t["meta"]["facts"][0].update(status="SURE"), "VERIFIED, MAPPED, REPORTED or ASSUMED"),
    (lambda t: t["vehicles"][0]["y"].pop(), 'list "y" has 2 numbers but "x" has 3'),
    (lambda t: t["vehicles"][0].update(start=9), "goes on past the last step"),
    (lambda t: t["vehicles"][0].update(l=[0, 0, 5]), 'list "l"'),
    (lambda t: t["vehicles"][0].update(a=[1, None, 2]), 'list "a"'),
    (lambda t: t["links"].append({"i": 3, "from": "a_0", "to": "zz", "dir": "s", "x": 0, "y": 0}), "not in"),
    (lambda t: t.update(phases=[[0, "G"], [0, "r"]]), "step numbers must go up"),
])
def test_helpful_errors(change, words):
    t = copy.deepcopy(small())
    change(t)
    with pytest.raises(make_page.TraceError) as error:
        make_page.build_page(t)
    assert words in str(error.value)


def test_command_line(tmp_path, capsys):
    source, target = tmp_path / "t.json", tmp_path / "t.html"
    source.write_text(json.dumps(small()), encoding="utf-8")
    assert make_page.main(["x", str(source), str(target)]) == 0 and target.exists()
    source.write_text("{ not json", encoding="utf-8")
    assert make_page.main(["x", str(source), str(target)]) == 1
    assert "not valid JSON (line 1" in capsys.readouterr().out


@pytest.mark.parametrize("field, value", [
    ("diagnostic", "false"), ("share", 25), ("jams", {}),
    ("jams", [{"second": 5, "x": 1, "y": 2, "reason": "outside the clip"}]),
    ("jams", [{"second": 1, "x": "1", "y": 2, "reason": "invalid point"}]),
    ("jams", [{"second": 1, "x": 1, "y": 2, "reason": ""}]),
])
def test_optional_metadata_errors(field, value):
    t = small()
    t["meta"][field] = value
    with pytest.raises(make_page.TraceError, match=field):
        make_page.build_page(t)


def test_optional_metadata_survives_packing():
    t = small()
    t["meta"].update(diagnostic=True, share=0.25, run_version="v1",
                     jams=[dict(second=1.5, x=1, y=2, reason="ASSUMED example")])
    assert make_page.check(t) == []
    assert make_page.unpack(make_page.pack(t)) == t


def test_jam_at_exact_decimal_end():
    t = small()
    event = dict(second=2.1, x=1, y=2, reason="ASSUMED final sample")
    t["meta"].update(n_steps=4, step_s=0.7, jams=[event])
    assert make_page.check(t) == []
    event["second"] = 2.100001
    assert any("within the recording" in problem for problem in make_page.check(t))
