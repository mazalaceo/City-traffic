"""Pre-run locking and complete command workflow with synthetic fixtures."""
import gzip
import json
from pathlib import Path

import pytest

from tool import checked_lock, clean, evaluate, freeze, rules, write_new


def setup(tmp_path, mornings=2):
    rule = tmp_path / "rules.json"
    rule.write_text(json.dumps({"limits": {k: 1 for k in ("lifts", "stand300", "delay", "not_finished")},
                                "begin": 0, "end": 12, "step": 1}))
    route = tmp_path / "routes.xml"
    route.write_text('<routes><vehicle id="a" depart="0"/></routes>')
    schedule = [{"morning": str(i), "seed": 42 + i,
                 **{side: {"routes": str(route), "output": str(tmp_path / f"{side}{i}")}
                    for side in ("control", "candidate")}} for i in range(mornings)]
    plan = tmp_path / "schedule.json"
    plan.write_text(json.dumps(schedule))
    return rule, route, plan, tmp_path / "lock.json", schedule


def outputs(schedule):
    for row in schedule:
        for side in ("control", "candidate"):
            folder = Path(row[side]["output"])
            folder.mkdir()
            loss = 2 if side == "candidate" else 1
            header = f'''<!-- <sumoConfiguration><seed value="{row['seed']}"/>
<route-files value="{row[side]['routes']}"/>
<begin value="0"/><end value="12"/><step-length value="1"/><precision value="17"/>
<tripinfo-output.write-unfinished value="true"/><tripinfo-output.write-undeparted value="true"/>
</sumoConfiguration> -->'''
            trip = (f'<tripinfos><tripinfo id="a" depart="0" arrival="10" '
                    f'timeLoss="{loss}" departDelay="0"/></tripinfos>')
            (folder / "tripinfo.xml").write_text(header + trip)
            with gzip.open(folder / "fcd.xml.gz", "wt") as stream:
                stream.write(header + '<fcd-export>' + ''.join(
                    f'<timestep time="{i}">' + ('<vehicle id="a" speed="1"/>' if i < 10 else '') + '</timestep>'
                    for i in range(12)) + '</fcd-export>')
            (folder / "sumo.log").write_text('Simulation ended at time: 12.000.\n')


def test_full_workflow(tmp_path):
    rule, route, plan, lock, schedule = setup(tmp_path, 10)
    frozen = freeze(rule, plan, lock)
    assert not Path(frozen["rules_path"]).is_absolute()
    assert all(not Path(r[side]["routes"]).is_absolute() for r in frozen["runs"] for side in ("control",
        "candidate"))
    outputs(schedule)
    result = evaluate(lock, 500)
    assert result["rules_sha256"] == frozen["rules_sha256"]
    assert result["answer"] == "BROKEN"
    assert result["measures"]["delay"]["for_met"]["ratio"] == 2
    target = tmp_path / "result.json"
    write_new(target, result)
    assert json.loads(target.read_text())["answer"] == "BROKEN"
    with pytest.raises(FileExistsError):
        write_new(target, result)


def test_changed_rules_or_routes_refused(tmp_path):
    rule, route, plan, lock, _ = setup(tmp_path)
    freeze(rule, plan, lock)
    original = rule.read_text()
    rule.write_text(original + '\n')
    with pytest.raises(ValueError, match="rules changed"):
        checked_lock(lock)
    rule.write_text(original)
    route.write_text(route.read_text().replace('depart="0"', 'depart="1"'))
    with pytest.raises(ValueError, match="routes changed"):
        checked_lock(lock)


def test_preexisting_output_unequal_cars_and_empty_schedule(tmp_path):
    rule, route, plan, lock, schedule = setup(tmp_path)
    other = tmp_path / "other.xml"
    other.write_text('<routes><vehicle id="b" depart="0"/></routes>')
    schedule[0]["candidate"]["routes"] = str(other)
    plan.write_text(json.dumps(schedule))
    with pytest.raises(ValueError, match="unequal"):
        freeze(rule, plan, lock)
    schedule[0]["candidate"]["routes"] = str(route)
    Path(schedule[0]["control"]["output"]).mkdir()
    plan.write_text(json.dumps(schedule))
    with pytest.raises(ValueError, match="absent"):
        freeze(rule, plan, lock)
    plan.write_text('[]')
    with pytest.raises(ValueError, match="empty"):
        freeze(rule, plan, lock)


def test_unconfigured_limits_missing_output_and_wrong_seed(tmp_path):
    rule, route, plan, lock, schedule = setup(tmp_path)
    value = json.loads(rule.read_text())
    value["limits"]["delay"] = None
    rule.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="owner"):
        rules(rule)
    value["limits"]["delay"] = 1
    rule.write_text(json.dumps(value))
    freeze(rule, plan, lock)
    with pytest.raises(FileNotFoundError):
        evaluate(lock)
    outputs(schedule)
    path = Path(schedule[0]["candidate"]["output"]) / "tripinfo.xml"
    path.write_text(path.read_text().replace('<seed value="42"', '<seed value="99"'))
    with pytest.raises(ValueError, match="seed"):
        evaluate(lock)


def test_unequal_departures(tmp_path):
    rule, route, plan, lock, schedule = setup(tmp_path)
    other = tmp_path / "other.xml"
    other.write_text('<routes><vehicle id="a" depart="1"/></routes>')
    schedule[0]["candidate"]["routes"] = str(other)
    plan.write_text(json.dumps(schedule))
    with pytest.raises(ValueError, match="unequal"):
        freeze(rule, plan, lock)


@pytest.mark.parametrize("option,old,new", [("precision", "17", "2"), ("seed", "42", "99")])
def test_mismatched_fcd_header_refused(tmp_path, option, old, new):
    rule, route, plan, lock, schedule = setup(tmp_path)
    freeze(rule, plan, lock)
    outputs(schedule)
    path = Path(schedule[0]["candidate"]["output"]) / "fcd.xml.gz"
    with gzip.open(path, "rt") as stream:
        content = stream.read()
    with gzip.open(path, "wt") as stream:
        stream.write(content.replace(f'<{option} value="{old}"', f'<{option} value="{new}"'))
    with pytest.raises(ValueError, match="FCD header differs"):
        evaluate(lock)


@pytest.mark.parametrize("seed", [42.9, True, -1, 2147483648])
def test_invalid_schedule_seed_refused(tmp_path, seed):
    rule, route, plan, lock, schedule = setup(tmp_path)
    schedule[0]["seed"] = seed
    plan.write_text(json.dumps(schedule))
    with pytest.raises(ValueError, match="SUMO integer"):
        freeze(rule, plan, lock)
