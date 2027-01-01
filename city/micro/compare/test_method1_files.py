"""Finished-sequence evidence checks, using tiny made-up files only."""
import gzip
import json
import lzma
from pathlib import Path
import time

import pytest

import method1
from city.micro.learn.sequences.common import atomic, digest


def zipped(path, text):
    opener = lzma.open if path.suffix == ".xz" else gzip.open
    with opener(path, "wt") as stream:
        stream.write(text)


@pytest.fixture
def experiment(tmp_path, monkeypatch):
    root = tmp_path
    atomic(root / "lock.json", {"created_ns": 0})
    net = root / "net.xml"
    net.write_text("map")
    lock = {"inputs": {"net_F": str(net), "net_D": str(net)}}
    monkeypatch.setattr(method1, "checked", lambda root: lock)
    monkeypatch.setattr(method1, "check_pair", lambda folder, lock: {"seed": int(folder.name[5:])})
    for seed in range(101, 121):
        pair = root / f"seed_{seed}"
        pair.mkdir()
        for side in ("F", "D"):
            zipped(pair / f"{side}.trips.xml.gz", '<routes><trip id="a" depart="0" from="in" to="out"/></routes>')
            run = pair / side
            run.mkdir()
            (run / "days.jsonl").write_text(''.join(json.dumps({"day": d}) + '\n' for d in range(1, 13)))
            for day in (10, 11, 12):
                raw = run / f"day_{day:03d}"
                raw.mkdir()
                route = raw / "routes.rou.xml"
                zipped(raw / "routes.rou.xml.xz", '<routes><vehicle id="a" depart="0"><route edges="in out"/></vehicle></routes>')
                opts = {"seed": seed * 1000 + day, "begin": 0, "end": 5399, "step-length": 1,
                    "threads": 1, "time-to-teleport": 300, "net-file": net,
                    "route-files": route, "tripinfo-output.write-unfinished": "true",
                    "tripinfo-output.write-undeparted": "true"}
                header = '<!-- <sumoConfiguration>' + ''.join(f'<{k} value="{v}"/>' for k, v in opts.items()) + '</sumoConfiguration> -->'
                zipped(raw / "tripinfo.xml.gz", header + '<tripinfos><tripinfo id="a" depart="0" arrival="100" timeLoss="50" departDelay="0" routeLength="200"/></tripinfos>')
                zipped(raw / "sumo.log.gz", 'Simulation ended at time: 5399.00.\n')
                flags = ["-n", "-r", "-a", "--begin", "--end", "--seed", "--no-step-log",
                    "--time-to-teleport", "--tripinfo-output", "--tripinfo-output.write-unfinished",
                    "--tripinfo-output.write-undeparted", "--vehroute-output", "--vehroute-output.exit-times",
                    "--vehroute-output.write-unfinished", "--log", "--step-length", "--threads"]
                command = ["sumo", *[v for k in flags for v in (k, "fixture")]]
                atomic(raw / "command.json", command)
                atomic(raw / "outcome.json", {})
                atomic(raw / "receipt.json", {"seed": seed, "side": side, "day": day,
                    "created_ns": time.time_ns(), "lock_sha256": digest(root / "lock.json"),
                    "command": command, "files": {p.name: digest(p) for p in raw.iterdir()}})
            refresh(run, root, seed, side)
    return root


def refresh(run, root, seed, side):
    atomic(run / "complete.json", {"seed": seed, "side": side, "days": 12,
        "lock_sha256": digest(root / "lock.json"),
        "files": {str(p.relative_to(run)): digest(p) for p in run.rglob("*")
                  if p.is_file() and p.name != "complete.json"}})


def test_complete_pipeline_and_second_judgement_refused(experiment):
    result = method1.judge(experiment)
    assert result["answer"] == "ACCEPTED"
    assert result["overall"]["F"]["delay_lower"] == 50
    assert result["overall"]["D"]["trip_time_s"] == 100
    assert result["overall"]["D"]["shares"]["lifts"] == 0
    assert result["totals"]["D"]["scheduled_car_mornings"] == 60
    assert result["sequences"][0]["totals"]["F"]["scheduled_car_mornings"] == 3
    with pytest.raises(ValueError, match="second judgement"):
        method1.judge(experiment)


def test_exhausted_sequence_makes_the_only_verdict_inconclusive(experiment, monkeypatch):
    run = experiment / "seed_101/F"
    (run / "complete.json").unlink()
    atomic(run / "failed.json", {"attempts": 2, "failures": ["first", "second"],
        "day": 1, "sim_seed": 101001, "lock_sha256": digest(experiment / "lock.json")})
    def no_partial_decision(*args):
        raise AssertionError("a failed sequence must not enter an ordinary judgement")
    monkeypatch.setattr(method1, "analyze", no_partial_decision)
    result = method1.judge(experiment)
    assert result["answer"] == "INCONCLUSIVE"
    assert result["failed_sequences"][0]["seed"] == 101
    assert result["maps_tried"] == 1


@pytest.mark.parametrize("kind", ["edited", "missing_car", "departure", "end", "missing_sequence", "extra_sequence"])
def test_bad_finished_files_are_refused(experiment, kind):
    root = experiment
    run = root / "seed_101/F"
    raw = run / "day_010"
    if kind == "edited":
        with open(raw / "tripinfo.xml.gz", "ab") as stream:
            stream.write(b"edited")
    elif kind == "missing_sequence":
        (root / "seed_101").rename(root / "absent")
    elif kind == "extra_sequence":
        (root / "seed_121").mkdir()
    else:
        path = raw / "tripinfo.xml.gz" if kind == "missing_car" else raw / "routes.rou.xml.xz"
        opener = lzma.open if path.suffix == ".xz" else gzip.open
        with opener(path, "rt") as stream:
            text = stream.read()
        if kind == "missing_car":
            text = text.replace('id="a"', 'id="missing"')
        elif kind == "departure":
            text = text.replace('depart="0"', 'depart="1"')
        else:
            text = text.replace('in out', 'in wrong')
        zipped(path, text)
        receipt = json.loads((raw / "receipt.json").read_text())
        receipt["files"][path.name] = digest(path)
        atomic(raw / "receipt.json", receipt)
        refresh(run, root, 101, "F")
    with pytest.raises(ValueError):
        method1.judge(root)


def test_unreceipted_standing_counts_are_refused(experiment):
    atomic(experiment / "seed_101/F/day_010/standing.json", ["a"])
    with pytest.raises(ValueError, match="receipt"):
        method1.judge(experiment)


def test_negative_delay_cannot_cancel_departure_wait(experiment):
    raw = experiment / "seed_101/F/day_010"
    path = raw / "tripinfo.xml.gz"
    with gzip.open(path, "rt") as stream:
        text = stream.read()
    zipped(path, text.replace('timeLoss="50" departDelay="0"',
                              'timeLoss="-1" departDelay="51"'))
    # Test the reader directly so a checksum rejection cannot mask the defect.
    lock = {"inputs": {"net_F": str(experiment / "net.xml")}}
    with pytest.raises(ValueError, match="negative entered-car"):
        method1.morning(raw, "F", 101, 10, lock)


def test_reference_import_checks_receipts_and_same_cars(experiment, tmp_path, monkeypatch):
    import shutil
    from city.micro.learn.sequences.reference import validate_reference, import_reference
    from city.micro.learn.sequences.common import REPO, POLICY
    root = experiment
    inputs = {'net_F':str(root/'net.xml'),'net_D':str(root/'net.xml')}
    atomic(root/'lock.json', {'created_ns':0, 'mode':'method1','policy':POLICY,
        'repository':str(REPO),'files':{}, 'inputs':inputs,'maps_tried':1})
    for seed in range(101,121):
        for side in ('F','D'):
            run = root/f'seed_{seed}'/side
            for day in (10,11,12):
                receipt = run/f'day_{day:03d}/receipt.json'
                value = json.loads(receipt.read_text())
                value['lock_sha256'] = digest(root/'lock.json')
                atomic(receipt,value)
            refresh(run,root,seed,side)
    method1.judge(root)
    validate_reference(root)
    target = root/'next_result'
    lock={'reference':str(root),'reference_lock_sha256':digest(root/'lock.json'),
          'reference_result_sha256':digest(root/'result.json'), 'inputs':inputs,
          'maps_tried':2,'created_ns':0}
    atomic(target/'lock.json',lock)
    for seed in range(101,121):
        pair=target/f'seed_{seed}'
        pair.mkdir()
        for side in ('F','D'):
            shutil.copyfile(root/f'seed_{seed}/{side}.trips.xml.gz',pair/f'{side}.trips.xml.gz')
        import_reference(target,seed,lock)
        run=pair/'D'
        shutil.copytree(root/f'seed_{seed}/D',run)
        for day in (10,11,12):
            raw=run/f'day_{day:03d}'
            with gzip.open(raw/'tripinfo.xml.gz','rt') as stream:
                text=stream.read().replace(str(root/f'seed_{seed}/D'),str(run))
            zipped(raw/'tripinfo.xml.gz',text)
            receipt=json.loads((raw/'receipt.json').read_text())
            receipt['lock_sha256']=digest(target/'lock.json')
            receipt['files']['tripinfo.xml.gz']=digest(raw/'tripinfo.xml.gz')
            atomic(raw/'receipt.json',receipt)
        refresh(run,target,seed,'D')
    assert (target/'seed_101/F/import.json').exists()
    assert (target/'seed_101/F/day_010/tripinfo.xml.gz').read_bytes() == (root/'seed_101/F/day_010/tripinfo.xml.gz').read_bytes()
    monkeypatch.setattr(method1,'checked',lambda folder: json.loads((folder/'lock.json').read_text()))
    result=method1.judge(target)
    assert result['answer'] == 'ACCEPTED'
    assert result['maps_tried'] == 2
    assert result['overall']['F']['delay_lower'] == 50
    mismatch=root/'wrong_cars'
    (mismatch/'seed_101').mkdir(parents=True)
    zipped(mismatch/'seed_101/F.trips.xml.gz','<routes><trip id="wrong" depart="0" from="in" to="out"/></routes>')
    with pytest.raises(ValueError,match='cars, departures or ends'):
        import_reference(mismatch,101,lock)
    (root/'seed_101/F/day_010/tripinfo.xml.gz').write_bytes(b'edited')
    with pytest.raises(ValueError,match='changed'):
        validate_reference(root)
