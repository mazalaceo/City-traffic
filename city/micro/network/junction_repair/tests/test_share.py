"""Hand-made example: the smaller share is part of the larger one and the same for both drawings."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import share


def test_share(tmp_path):
    for case in ("base", "trial"):
        d = tmp_path / case
        d.mkdir()
        (d / "net.xml").write_text("<net/>")
        (d / "cars.xml").write_text("<routes>" + "".join(f'<vehicle id="v{i}"/>' for i in range(400)) + "</routes>")
        for pct in (50, 25):
            share.prepare(d, tmp_path / str(pct) / case, pct)
    read = lambda pct, case: (tmp_path / str(pct) / case / "cars.xml").read_text()
    assert read(50, "base") == read(50, "trial")
    names = [{f"v{i}" for i in range(400) if f'"v{i}"' in read(pct, "base")} for pct in (50, 25)]
    assert names[1] < names[0] and 150 < len(names[0]) < 250 and 60 < len(names[1]) < 140
