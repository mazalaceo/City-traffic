"""Small recordings and shared offline pages for Node and browser tests."""
import json

import pytest

import build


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


@pytest.fixture
def trace():
    return made_up_trace()


@pytest.fixture(scope="session")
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
    # A stale catalogue claims a match. The second file has a different schedule.
    trace["meta"].update(place="ASSUMED crossroads")
    trace["vehicles"][0]["id"] = "split#A"
    pair = []
    for rule, letter in [("One", "a"), ("Two", "b")]:
        trace["meta"].update(rule=rule, schedule_sha256=letter * 64)
        path = tmp_path / f"{rule}.json"
        path.write_text(json.dumps(trace))
        pair.append(path)
    build.build(tmp_path / "mismatch", pair)
    manifest = tmp_path / "mismatch/manifest.js"
    manifest.write_text(manifest.read_text().replace("b" * 64, "a" * 64))
    # The same car has a recording gap in one run only.
    trace["meta"]["schedule_sha256"] = "a" * 64
    continuous = trace["vehicles"][2]
    for key in build.make_page.COLUMNS:
        continuous[key] += [continuous[key][-1]] * 130
    trace["vehicles"].pop()
    pair[1].write_text(json.dumps(trace))
    build.build(tmp_path / "gap", pair)
    return tmp_path
