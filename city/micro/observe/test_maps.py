"""Quick checks on the filming maps. Run: pytest test_maps.py"""
import json

import make_maps as m

DATA = json.loads(m.EXTRACT.read_text())


def views():
    for key, cfg in m.JUNCTIONS.items():
        area = m.Area(DATA, cfg["lat"], cfg["lon"])
        for letter, (x, y, targets, _, _) in cfg["cameras"].items():
            yield key, letter, area, (x, y), targets, cfg


def test_every_camera_spot_is_off_the_road():
    for key, letter, area, spot, _, _ in views():
        assert m.road_clearance(area, spot) >= 4, (key, letter)


def test_stop_line_and_queue_fit_in_the_picture():
    for key, letter, area, spot, targets, cfg in views():
        for t in targets:
            view = m.camera_view(spot, m.approach_geometry(area, cfg["approaches"][t]))
            assert view["fits"], (key, letter, t, view["spread"])


def test_cars_drive_towards_the_junction():
    """Guards against reading a road the wrong way round."""
    for cfg in m.JUNCTIONS.values():
        area = m.Area(DATA, cfg["lat"], cfg["lon"])
        for spec in cfg["approaches"].values():
            g = m.approach_geometry(area, spec)
            assert (g["stop"][0] ** 2 + g["stop"][1] ** 2) < (g["queue"][0] ** 2 + g["queue"][1] ** 2)


def test_pictures_are_drawn(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "OUT", tmp_path)
    for key, cfg in m.JUNCTIONS.items():
        m.draw_junction(DATA, key, cfg)
    m.draw_corridor(DATA)
    m.draw_framing()
    assert len(list(tmp_path.glob("*.png"))) == 5
