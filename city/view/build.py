"""Rebuild the offline city and viewer with the bundled recordings or with ubtrace JSON files."""
import argparse
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "micro" / "viewer"))
import make_page  # noqa: E402

TAG = b'<script id="data" type="application/json">'
SLOT = b"<!--DATA-->"
PREFIX = "window.recordings = "


MICRO = HERE.parent / "micro"


def settlement(question):
    """ASSUMED suggestions, chosen by the subject of each evidence row."""
    text = question.lower()
    if "merge" in text or "gives way" in text:
        return "Dated views of the signs and lane lines on both approaches, plus video of merging cars."
    if "ban" in text or "u-turn" in text:
        return "Current turn orders and dated photos of the signs facing each approach."
    if "arrow" in text or "times" in text:
        return "The current signal plan or timed video of complete light cycles, with photos of lane arrows."
    return "A recent dated view of every approach or a current junction plan from the operator."


def merge_point(node, evidence):
    """Match the published node to the OpenStreetMap road cited by the CSV."""
    edges = ET.parse(MICRO / "pilot/enebish/edges.edg.xml")
    roads = {e.get("id").lstrip("-").split("#")[0] for e in edges.findall("edge")
             if node in (e.get("from"), e.get("to"))}
    points = {(float(r["lat"]), float(r["lon"])) for r in evidence
              if r["status"] == "MAPPED" and "/way/" in r["source_url"]
              and r["source_url"].split("/way/")[-1] in roads}
    if len(points) != 1:
        raise ValueError(f"Cannot locate study junction {node} unambiguously")
    return points.pop()


def studies(path, evidence):
    """Keep the published ranges, labels and cautions together."""
    results = {}
    for section in path.read_text(encoding="utf-8").split("\n## ")[1:]:
        heading, body = section.split("\n", 1)
        if match := re.search(r"\(([0-9.]+), ([0-9.]+);", heading):
            point = tuple(map(float, match.groups()))
        elif match := re.search(r"\(junction (\d+)\)", heading):
            point = merge_point(match.group(1), evidence)
        else:
            raise ValueError(f"Cannot locate study: {heading}")
        intro, table, notes = body.strip().split("\n\n", 2)
        rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in table.splitlines()]
        if point in results or len(rows) < 3 or any(len(r) != len(rows[0]) for r in rows):
            raise ValueError(f"Duplicate study or incomplete table: {heading}")
        results[point] = dict(heading=heading, intro=intro, columns=rows[0][1:], rows=rows[2:],
                              notes=notes.replace("**", "").replace("\n  ", " ").removeprefix("- ").split("\n- "))
    return results


def unknowns():
    with (MICRO / "evidence/junction_facts.csv").open(encoding="utf-8", newline="") as source:
        evidence = list(csv.DictReader(source))
    results = studies(MICRO / "variants/RESULTS.md", evidence)
    places = {}
    for row in evidence:
        if row["status"] != "UNKNOWN":
            continue
        point = float(row["lat"]), float(row["lon"])
        place = places.setdefault(point, dict(place=row["place"], lat=point[0], lon=point[1],
                                              questions=[], result=results.get(point)))
        question = row["movement_or_fact"]
        place["questions"].append(dict(text=question, settle=settlement(question)))
    return list(places.values())


def city_page():
    old = (HERE / "index.html").read_bytes()
    template = (HERE / "template.html").read_bytes()
    if old.count(TAG) != 1 or template.count(SLOT) != 1:
        raise ValueError("Expected one city data script and one template slot")
    start = old.index(TAG)
    end = old.index(b"</script>", start) + len(b"</script>")
    questions = json.dumps(unknowns(), ensure_ascii=False).replace("<", "\\u003c")
    return template.replace(b"/*QUESTIONS*/", questions.encode()).replace(SLOT, old[start:end])


def recording(source, file):
    trace = json.loads(source.read_text(encoding="utf-8"))
    # Old pilot files predate the flag. The app's collection is diagnostic.
    if isinstance(trace, dict) and isinstance(trace.get("meta"), dict):
        trace["meta"].setdefault("diagnostic", True)
    data = make_page.checked_data(trace)
    m = trace["meta"]
    row = {key: m.get(key) for key in ("place", "lat", "lon", "run_version", "share", "seed", "sumo_version", "description", "context", "learned")}
    if "rule" in m:
        row.update(rule=m["rule"], schedule_sha256=m["schedule_sha256"])
    row.update(file=file, version=trace["version"], seconds=m["n_steps"] * m["step_s"])
    return row, f'document.getElementById("data").textContent = "{data}";\n'


def write_recordings(folder, sources, refresh_place=False):
    if sources:
        rows = []
        for i, source in enumerate(sources, 1):
            row, script = recording(source, f"recording-{i}.js")
            (folder / row["file"]).write_text(script, encoding="ascii")
            rows.append(row)
    else:
        manifest = (HERE / "manifest.js").read_text(encoding="utf-8")
        rows = json.loads(manifest.removeprefix(PREFIX).rstrip(";\n"))
        if refresh_place:
            if len(rows) not in (3, 6, 11):
                raise ValueError("Use --place-clips with the bundled collection")
            rows = rows[:3]
        for row in rows:
            file = row["file"]
            if not re.fullmatch(r"recording-[a-z0-9-]+\.js", file):
                raise ValueError(f"Unexpected recording filename: {file}")
            (folder / file).write_bytes((HERE / file).read_bytes())
    return rows


def build(out, sources, place_clips=None, learned_clips=None):
    page = city_page()
    viewer = make_page.render("Vehicle simulation", "").replace(
        '<script type="application/octet-stream" id="data">',
        '<script src="manifest.js"></script>\n<script type="application/octet-stream" id="data">')
    out.mkdir(parents=True, exist_ok=True)
    # A bad input must not replace a clip under the previous manifest.
    with TemporaryDirectory(dir=out) as temp:
        folder = Path(temp)
        if sources and place_clips:
            raise ValueError("Use --place-clips with the bundled collection")
        preserved = []
        if place_clips and not learned_clips:
            previous = json.loads((HERE / "manifest.js").read_text().removeprefix(PREFIX).rstrip(";\n"))
            preserved = [r for r in previous if r.get("learned")]
        rows = write_recordings(folder, sources, refresh_place=bool(place_clips))
        if place_clips:
            for case in json.loads((MICRO / "variants/place.json").read_text()):
                row, script = recording(place_clips / (case["name"] + ".json"), f"recording-{len(rows)+1}.js")
                if len(script) >= 3_000_000:
                    raise ValueError("Place clip is too large")
                if not row.get("rule") or row["seed"] != 42 or row["seconds"] != 480:
                    raise ValueError("Expected a Place 1 rule, seed 42 and eight minutes")
                (folder / row["file"]).write_text(script, encoding="ascii")
                rows.append(row)
            if len({r["schedule_sha256"] for r in rows[3:]}) != 1 or len({r["rule"] for r in rows[3:]}) != 3:
                raise ValueError("Expected three distinct rules with one schedule")
        for row in preserved:
            (folder / row["file"]).write_bytes((HERE / row["file"]).read_bytes())
            rows.append(row)
        if learned_clips:
            rows = [r for r in rows if not r.get("learned")]
            for name in ("chingeltei-jam", "sambuu-jam", "sambuu-calm", "zaluuchuud-jam", "zaluuchuud-calm"):
                row, script = recording(learned_clips / (name + ".json"), f"recording-{len(rows)+1}.js")
                if len(script.encode()) >= 3_000_000 or row["seconds"] != 720:
                    raise ValueError("Expected a learned recording below 3 MB and twelve minutes")
                (folder / row["file"]).write_text(script, encoding="ascii")
                rows.append(row)
        listing = json.dumps(rows, ensure_ascii=False, indent=2)
        (folder / "manifest.js").write_text(PREFIX + listing + ";\n", encoding="utf-8")
        (folder / "viewer.html").write_text(viewer, encoding="utf-8")
        (folder / "index.html").write_bytes(page)
        if sum(f.stat().st_size for f in folder.iterdir()) >= 15_000_000:
            raise ValueError("Offline app exceeds 15 MB")
        for file in folder.iterdir():
            file.replace(out / file.name)
    print(f"Wrote {out / 'index.html'}, viewer.html, manifest.js and {len(rows)} recordings")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("traces", type=Path, nargs="*")
    parser.add_argument("--place-clips", type=Path)
    parser.add_argument("--learned-clips", type=Path)
    args = parser.parse_args()
    try:
        build(args.folder, args.traces, args.place_clips, args.learned_clips)
    except (ValueError, OSError, make_page.TraceError) as error:
        parser.error(str(error))
