"""Recheck historical evidence without pretending it was run with new code."""
import json
import math
from pathlib import Path

from counter import HERE,digest,lifts,read_trip,save
from learner_check import equal_xml
from validate import equal_trips,equal_routes,full_intervals,output_digest,stands,teleport_windows


def review():
    root=HERE
    data=Path('../../data')
    counts={}
    for case in ('tiny','cutout','city'):
        folder=root/'evidence_final'/case
        base=folder/'plain'
        for method in ('plain','pipe','libsumo'):
            result=json.loads((folder/method/'result.json').read_text())
            for name,expected in result['outputs'].items():
                if output_digest(folder/method/name)!=expected:
                    raise ValueError(f'{case}/{method}/{name} changed')
            counts[case]=equal_trips(base/'tripinfo.xml',folder/method/'tripinfo.xml')
            equal_routes(base/'vehroute.xml',folder/method/'vehroute.xml')
            assert lifts(base/'sumo.log')==lifts(folder/method/'sumo.log')
        assert (folder/'pipe/stands.jsonl').read_bytes()==(folder/'libsumo/stands.jsonl').read_bytes()
    tiny=root/'evidence_final/tiny'
    trip=read_trip(tiny/'plain/tripinfo.xml')
    text=(tiny/'plain/sumo.log').read_text()
    expected=full_intervals(tiny/'plain/fcd.xml.gz',trip,text,1501)
    actual=[json.loads(line) for line in (tiny/'libsumo/stands.jsonl').read_text().splitlines()]
    assert actual==expected
    ids=stands(tiny/'plain/fcd.xml.gz',
               {k:dict(depart=float(v['depart']),arrival=float(v['arrival'])) for k,v in trip.items()},
               0,1501,1,teleport_windows(text,1501))
    assert ids=={r['car'] for r in actual}
    source=data/'learned/D_s42/day_016'
    city=root/'evidence_final/city/plain'
    equal_trips(source/'tripinfo.xml',city/'tripinfo.xml',source_precision=True)
    equal_routes(source/'vehroute.xml',city/'vehroute.xml')
    assert lifts(source/'sumo.log')==lifts(city/'sumo.log')
    api=root/'evidence_learner'
    done=json.loads((api/'api_done.json').read_text())
    for name,expected_hash in done['outputs'].items():
        assert digest(api/name)==expected_hash
    for name in ('tripinfo.xml','vehroute.xml','edges.xml'):
        equal_xml(source/name,api/name)
    assert lifts(source/'sumo.log')==lifts(api/'sumo.log')
    totals=[]
    for file in sorted((root/'spread').glob('*/verified.json')):
        row=json.loads(file.read_text())
        folder=file.parent
        for name,expected_hash in row['retained'].items():
            assert digest(folder/name)==expected_hash
        source=data/'learned/D_s42'/folder.name
        for name,key in (('tripinfo.xml','source_trip'),('sumo.log','source_log')):
            assert digest(source/name)==row['inputs'][key]
        assert digest(data/'v25p/working.net.xml.gz')==row['inputs']['net']
        assert digest(data/f"learned/D_s42/day_{row['learned_day']:03}/routes.rou.xml")==row['inputs']['routes']
        cars=read_trip(source/'tripinfo.xml')
        events=[json.loads(line) for line in (folder/'stands.jsonl').read_text().splitlines()]
        ids={r['car'] for r in events}
        assert len(ids)==row['stand300'] and len(events)==row['stand_events']
        assert len(cars)==row['scheduled']
        if row['inputs']['source_routes'] is not None:
            assert digest(source/'vehroute.xml')==row['inputs']['source_routes']
        lifted={car for car,_,_ in lifts(source/'sumo.log')}
        assert len(lifts(source/'sumo.log'))==row['lifts']
        assert len(lifted)==row['lifted_cars']
        lower=upper=0
        for car,trip in cars.items():
            outside=float(trip['departDelay'])
            entered=float(trip['depart'])>=0
            elapsed=row['end']-float(trip['depart'])+outside if entered else outside
            delay=float(trip['timeLoss'])+outside if entered else outside
            censored=car in lifted or float(trip['arrival'])<0 or trip.get('vaporized','') not in ('','end')
            lower+=delay
            upper+=elapsed if censored else delay
        assert math.isclose(lower/len(cars),row['delay_lower_s'],rel_tol=0,abs_tol=1e-9)
        assert math.isclose(upper/len(cars),row['delay_upper_s'],rel_tol=0,abs_tol=1e-9)
        assert all(r['car'] in cars and r['end']-r['start']>=300
                   and row['begin']<=r['start']<=r['end']<row['end']
                   and r['end']<=r['closed_at']<=row['end'] for r in events)
        assert lifts(folder/'sumo.log')==lifts(source/'sumo.log')
        totals.append(len(ids))
    assert len(totals)==15
    result=dict(status='VERIFIED SOFTWARE TEST',historical_counts=counts,
                tiny_intervals=len(actual),tiny_unique=len({r['car'] for r in actual}),
                spread_cases=15,spread_stand_occurrences=sum(totals),
                native_xml_data_identical=True,
                limitation='Deleted spread trip/route output cannot be independently rechecked per car.',
                scope='Historical artifact recheck; no city simulation rerun with revised code.')
    save(root/'review_results.json',result)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    review()
