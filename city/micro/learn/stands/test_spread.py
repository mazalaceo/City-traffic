"""Check delay bounds and persistent descriptive summaries without simulation."""
import json

from counter import save
from spread import describe, metrics


def test_delay_bounds_include_all_scheduled_cars(tmp_path):
    source,work = tmp_path/'source',tmp_path/'work'
    source.mkdir()
    work.mkdir()
    trip = ('<tripinfos>'
            '<tripinfo id="done" depart="0" arrival="90" departDelay="0" duration="90" timeLoss="40"/>'
            '<tripinfo id="lift" depart="10" arrival="100" departDelay="10" duration="90" timeLoss="20"/>'
            '<tripinfo id="unfinished" depart="20" arrival="-1" departDelay="10" duration="80" timeLoss="10"/>'
            '<tripinfo id="outside" depart="-1" arrival="-1" departDelay="70" duration="0" timeLoss="0"/>'
            '</tripinfos>')
    log = "Teleporting vehicle 'lift'; lane='e_0', time=50.00.\n"
    for folder in (source,work):
        (folder/'tripinfo.xml').write_text(trip)
        (folder/'sumo.log').write_text(log)
    (work/'stands.jsonl').write_text('')
    save(work/'result.json',dict(stand300=0,stand_events=0,lifts=1,seconds=1,simulator_peak_kib=10,outputs={}))
    result = metrics(work,source,100)
    assert result['scheduled'] == 4
    assert result['delay_lower_s'] == (40+30+20+70)/4
    assert result['delay_upper_s'] == (40+100+90+70)/4
    assert result['not_finished'] == 2
    assert result['never_entered'] == 1


def test_describe_keeps_null_correlation_when_constant(tmp_path):
    (tmp_path/'day_016').mkdir()
    save(tmp_path/'day_016/verified.json',dict(run='day_016',scheduled=3,stand300=0,stand_events=0,
         lifts=0,lifted_cars=0,not_finished=0,never_entered=0,delay_lower_s=2,delay_upper_s=2,
         seconds=1,simulator_peak_kib=10))
    describe(tmp_path)
    result = json.loads((tmp_path/'summary.json').read_text())
    assert result['count'] == 1
    assert result['stand300']['cv'] is None
    assert result['pearson_stand_lifts'] is None


def test_describe_matches_known_spread_and_preserves_both_delay_bounds(tmp_path):
    for name,stands,lifts,delay in [('day_016',10,1,20),('day_017',30,3,40)]:
        (tmp_path/name).mkdir()
        save(tmp_path/name/'verified.json',dict(run=name,scheduled=100,stand300=stands,stand_events=stands,
             lifts=lifts,lifted_cars=lifts,not_finished=0,never_entered=0,
             delay_lower_s=delay,delay_upper_s=delay+10,seconds=1,simulator_peak_kib=10))
    describe(tmp_path)
    result = json.loads((tmp_path/'summary.json').read_text())
    assert result['stand300']['mean'] == 20
    assert result['stand300']['min'] == 10
    assert result['stand300']['max'] == 30
    assert abs(result['pearson_stand_lifts']-1) < 1e-12
    assert result['delay_upper_s']['mean'] == 40
