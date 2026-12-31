"""SOFTWARE TEST. Only runs satisfying the recorded stop rule may get a positive label."""
import json

import learn_maps as tiny
import run


def example(folder, seed, minutes, shares, weight=0.5):
    folder.mkdir()
    cfg = dict(seed=seed, learn_weight=weight, min_days=3, stop_days=2, stop_share=0.05)
    (folder / "config.json").write_text(json.dumps(cfg))
    with (folder / "days.jsonl").open("w") as f:
        for day, share in enumerate(shares, 1):
            row = dict(day=day, can_save_share=share, gap=0.02, mean_trip_min=minutes, teleports=seed,
                       unfinished_on_road=1, never_entered=0, converged=(day == len(shares)))
            print(json.dumps(row), file=f)
    return str(folder)


def test_arm_ranges_and_stop_rule(tmp_path, capsys):
    a = example(tmp_path / "a", 5, 12, [0.1, 0.05, 0.01])
    b = example(tmp_path / "b", 7, 16, [0.01, 0.01])
    c = example(tmp_path / "c", 5, 40, [0.1, 0.04, 0.03], weight=0.4)
    run.main(["--report", a, b])
    output = capsys.readouterr().out
    assert "converged" not in output.lower()
    assert "12..16" in output and "5..7" in output
    run.main(["--report", "base=" + a, "base=" + b, "other=" + c])
    output = capsys.readouterr().out
    base = next(line for line in output.splitlines() if line.startswith("base "))
    other = next(line for line in output.splitlines() if line.startswith("other "))
    assert "5,7" in base and "12..16" in base and "40" not in base
    assert "converged" not in base and "0/2" in base
    assert "converged" in other and "40" in other
    assert "lower bound" in output and "SOFTWARE TEST" in output


def test_partial_success_and_missing_settings(tmp_path, capsys):
    a = example(tmp_path / "a", 1, 9, [0.1, 0.01, 0.01])
    b = example(tmp_path / "b", 2, 8, [0.1, 0.06, 0.01])
    run.main(["--report", a, b])
    output = capsys.readouterr().out
    assert "1/2" in output and "converged" not in output
    (tmp_path / "a" / "config.json").unlink()
    run.main(["--report", a])
    output = capsys.readouterr().out
    assert "unknown" in output and "converged" not in output


def test_truncated_history_cannot_certify_min_days(tmp_path, capsys):
    folder = example(tmp_path / "run", 5, 40, [0.1, 0.04, 0.03])
    log = tmp_path / "run" / "days.jsonl"
    rows = log.read_text().splitlines()
    log.write_text("\n".join(rows[1:]) + "\n")
    run.main(["--report", folder])
    output = capsys.readouterr().out
    assert "unknown" in output and "converged" not in output


def test_identical_folder_names_in_distinct_arms(tmp_path, capsys):
    (tmp_path / "before").mkdir()
    (tmp_path / "after").mkdir()
    a = example(tmp_path / "before" / "seed5", 5, 8, [0.1, 0.08, 0.07])
    b = example(tmp_path / "after" / "seed5", 5, 7, [0.1, 0.08, 0.07], weight=0.4)
    run.main(["--report", a, b])
    output = capsys.readouterr().out
    assert "before" in output and "after" in output


def test_real_arm_ranges(tmp_path, capsys):
    """SOFTWARE TEST. Neither arm can pass by day 3 with default minimum day 8."""

    trips = tiny.demand(tmp_path)
    folders = []
    expected = {}
    for name, extra in [("one", []), ("two", tiny.LONG)]:
        net = tiny.build(tmp_path, name, tiny.ENDS + tiny.SHORT + extra, lights={"m": (20, 40)})
        minutes = []
        for seed in (1, 2, 3):
            settings = tmp_path / "config.json"
            settings.write_text(json.dumps(dict(net=net, trips=trips, seed=seed, days=3)))
            out = tmp_path / f"{name}{seed}"
            run.main([str(settings), "--out", str(out)])
            days = tiny.day_lines(out)
            assert len(days) == 3 and all(day["scheduled"] == 225 for day in days)
            minutes.append(days[-1]["mean_trip_min"])
            folders.append(f"{name}={out}")
        expected[name] = f"{min(minutes)}..{max(minutes)}"

    capsys.readouterr()
    run.main(["--report", *folders])
    output = capsys.readouterr().out
    assert "converged" not in output and output.count("0/3") == 2
    for name, bounds in expected.items():
        line = next(s for s in output.splitlines() if s.startswith(name + " "))
        assert "1,2,3" in line and bounds in line
    print(output)


def test_folder_name_with_equals_sign(tmp_path, capsys):
    folder = example(tmp_path / "seed=3", 3, 10, [0.1, 0.2])
    run.main(["--report", folder])
    output = capsys.readouterr().out
    assert "seed=3" in output and "converged" not in output
