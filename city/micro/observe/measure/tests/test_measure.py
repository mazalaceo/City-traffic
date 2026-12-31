"""measure.py on hand-made taps (known answers), the sealed exam, and the how-much-video study."""
import os
import statistics
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import how_much      # noqa: E402
import measure       # noqa: E402

HEADER = "time_s,clock,event,lane,value,big,last\n"


def one_cycle(start, disturbed=False, big_at=None):
    """A green of 30 s, 3 s yellow, cycle 90 s.  8 cars: gaps 3.0 2.5 2.2 2.1, then 2.0 each."""
    rows = [(start, "green", "", ""), (start, "queue", 1, 8), (start + 30, "yellow", "", ""),
            (start + 33, "red", "", ""), (start + 35, "cross_green", "", "")]
    t = start
    for i, gap in enumerate([3.0, 2.5, 2.2, 2.1, 2.0, 2.0, 2.0, 2.0]):
        t += gap
        rows.append((t, "car", 1, ""))
    rows += [(start + 31, "car", 1, ""), (start + 34, "car", 1, "")]        # one on yellow, one on red
    out = []
    for t, event, lane, value in rows:
        number = len([r for r in out if ",car," in r])          # which car of this green this is
        is_car = event == "car"
        big = 1 if is_car and big_at == number else ""
        last = 1 if is_car and number == 7 else ""
        out.append("%.3f,,%s,%s,%s,%s,%s\n" % (t, event, lane, value, big, last))
    if disturbed:
        out.append("%.3f,,disturbed,,,,\n" % (start + 1))
    return out


def make_file(folder, name, cycles, head="", **kw):
    path = os.path.join(str(folder), name)
    with open(path, "w") as f:
        f.write(head + HEADER)
        for k in range(cycles):
            f.writelines(one_cycle(100 + 90 * k, **kw))
        f.write("%.3f,,green,,,,\n" % (100 + 90 * cycles))
    return path


def test_known_answers(tmp_path):
    meta, taps = measure.read(make_file(tmp_path, "a.csv", 6, head="# junction: test\n"))
    m = measure.measure(taps)
    assert meta["junction"] == "test" and m["cycles"] == 6 and not m["left_out"]
    for key, want in (("cycle", 90), ("green", 30), ("yellow", 3), ("go", 33), ("red", 57), ("allred", 2)):
        assert m[key]["value"] == pytest.approx(want), key
        assert m[key]["range"] == pytest.approx((want, want))
    lane = m["lanes"][1]
    assert m["headway"]["value"] == pytest.approx(2.0) and m["headway"]["cars"] == 6 * 4
    assert m["lost"]["value"] == pytest.approx(9.8 - 8.0)
    assert lane["cars"]["value"] == 10 and lane["queue"]["value"] == 8
    assert lane["on_yellow"]["total"] == 6 and lane["on_red"]["total"] == 6


def test_left_out_and_big(tmp_path):
    _, taps = measure.read(make_file(tmp_path, "a.csv", 6, disturbed=True))
    m = measure.measure(taps)
    assert m["cycles"] == 0 and len(m["left_out"]) == 6
    assert measure.text(m["headway"]) == "no data (0 cycles)"

    # a big second car: the gaps before and after it are not used for the 2nd and 3rd, and no lost time
    _, taps = measure.read(make_file(tmp_path, "b.csv", 6, big_at=1))
    m = measure.measure(taps)
    assert m["lanes"][1]["big"] == 6 and m["lost"]["n"] == 0

    # a missing red: that green is not used
    path = make_file(tmp_path, "c.csv", 2)
    lines = open(path).read().replace("133.000,,red,,,,\n", "")
    open(path, "w").write(lines)
    m = measure.measure(measure.read(path)[1])
    assert m["cycles"] == 1 and "yellow" in m["left_out"][0][1]


def queue_taps(cars, mark):
    """One green of 30 s with cars crossing at these seconds; car number `mark` (from 0) carries L."""
    plain = dict(lane=None, value=None, big=False, last=False)
    taps = [dict(plain, t=t, event=e) for t, e in ((0, "green"), (30, "yellow"), (33, "red"), (90, "green"))]
    taps += [dict(plain, t=t, event="car", lane=1, last=k == mark) for k, t in enumerate(cars)]
    return sorted(taps, key=lambda x: x["t"])


def test_where_the_queue_ends():
    cars = [3.0, 5.5, 7.7, 9.8, 11.8, 13.8, 24.0, 31.0]        # the one at 24 joined after green
    gaps = lambda mark: measure.cycles_of(queue_taps(cars, mark))[0][0]["lanes"][1]["gaps"]
    assert gaps(5) == pytest.approx([2.0, 2.0])                # L on the 6th: the late car is not timed
    assert gaps(7) == pytest.approx([2.0, 2.0, 10.2])          # L crosses on yellow: all cars on green count
    assert gaps(None) == []                                    # no L, nothing: no other rule takes over
    m = measure.measure(queue_taps(cars, None))
    assert measure.text(m["headway"]) == "no data (0 cycles)" and measure.text(m["lost"]) == "no data (0 cycles)"
    assert "no data: no green had 5 or more cars" in measure.report("x", {}, m)


def test_never_a_number_alone(tmp_path):
    m = measure.measure(measure.read(make_file(tmp_path, "a.csv", 3))[1])
    assert "TOO FEW cycles (3, need 5): no range" in measure.text(m["headway"])
    m = measure.measure(measure.read(make_file(tmp_path, "b.csv", 6))[1])
    said = measure.text(m["headway"])
    assert "95% range" in said and "6 cycles" in said and "too narrow" not in said
    assert "probably too narrow" in measure.text(m["headway_median"])     # the median with few cycles
    m = measure.measure(measure.read(make_file(tmp_path, "c.csv", 12))[1])
    assert "too narrow" not in measure.text(m["headway_median"])


def test_a_lane_counts_only_where_it_was_tapped(tmp_path):
    path = make_file(tmp_path, "a.csv", 6)
    extra = "".join("%.3f,,car,2,,,\n" % t for t in (192.0, 282.0))     # lane 2 only in greens 2 and 3
    open(path, "a").write(extra)
    m = measure.measure(measure.read(path)[1])
    assert m["lanes"][2]["cars"]["n"] == 2 and m["lanes"][1]["cars"]["n"] == 6


@pytest.mark.parametrize("name,head", [
    ("day3_east.csv", ""), ("Day-3 east.csv", ""), ("east.csv", "# exam: yes\n"),
    ("east.csv", "# date: 2027-01-28\n"), ("2027-01-28_east.csv", "")])
def test_sealed_exam(tmp_path, capsys, monkeypatch, name, head):
    log, date_file = tmp_path / "exam_log.txt", tmp_path / "exam_date.txt"
    date_file.write_text("# the exam day\n2027-01-28\n")
    monkeypatch.setattr(measure, "EXAM_LOG", str(log))
    monkeypatch.setattr(measure, "EXAM_DATE_FILE", str(date_file))
    secret = make_file(tmp_path, name, 6, head=head + "# junction: SECRET\n")
    ordinary = make_file(tmp_path, "monday.csv", 6)

    for extra in ([], ["--open-exam"], ["--open-exam", "--reason", "  "], ["--reason", "x"]):
        assert measure.main([ordinary, secret] + extra) == 2
        out = capsys.readouterr().out
        assert out.startswith("REFUSED") and "cycle" not in out and "SECRET" not in out and "monday" not in out
        assert not log.exists()

    assert measure.main([secret, "--open-exam", "--reason", "model frozen"]) == 0
    assert "SECRET" in capsys.readouterr().out
    assert "model frozen" in log.read_text() and os.path.basename(secret) in log.read_text()


def test_a_file_saved_again_by_excel(tmp_path):
    path = make_file(tmp_path, "a.csv", 2, head="# exam: yes,,,,,,\n# junction: test,,,,,,\n")
    assert measure.is_exam(path, None) and measure.read(path)[0]["junction"] == "test"


def test_the_range_of_a_plain_average_is_the_textbook_t_interval():
    values = [2.0, 2.4, 1.9, 2.2, 2.5, 2.1]
    r = measure.number(values, lambda cs: statistics.fmean(cs), lambda c: True)
    half = 2.571 * statistics.stdev(values) / len(values) ** 0.5          # t for 6 - 1
    assert r["range"] == pytest.approx((statistics.fmean(values) - half, statistics.fmean(values) + half))
    zeros = measure.number([0, 0, 0, 0, 1], lambda cs: statistics.fmean(cs), lambda c: True, count=True)
    assert zeros["range"][0] == 0                                          # a count cannot be below zero


def test_more_video_narrows_the_range_and_it_holds_the_truth():
    few, many = how_much.study(5, 0.2, trials=500), how_much.study(20, 0.2, trials=500)
    for name in ("headway", "lost"):
        assert many[name]["width"] < few[name]["width"]
        assert few[name]["held"] > 0.90 and many[name]["held"] > 0.90       # the old method: under 0.88 at 5
