"""Sequential descriptive counts for the supplied five days and three seeds."""
import argparse
import csv
import json
from pathlib import Path
import statistics

from counter import HERE, digest, execute, lifts, read_trip, save, sumo_command
from validate import equal_routes, equal_trips, output_digest, xml_input


def metrics(folder, source, end):
    with xml_input(source/'tripinfo.xml') as stream:
        expected = read_trip(stream)
    n = equal_trips(source/'tripinfo.xml',folder/'tripinfo.xml',source_precision=True)
    if (source/'vehroute.xml').exists():
        equal_routes(source/'vehroute.xml',folder/'vehroute.xml')
    if lifts(source/'sumo.log') != lifts(folder/'sumo.log'):
        raise AssertionError('source lifts differ')
    lifted = {car for car, _, _ in lifts(folder/'sumo.log')}
    lower = upper = 0
    unfinished = never = 0
    for car,row in expected.items():
        elapsed = end - float(expected[car]['depart']) + float(expected[car]['departDelay'])
        # Never-entered tripinfo carries elapsed waiting in departDelay.
        if float(row['depart']) < 0:
            elapsed = float(row['departDelay'])
            delay = elapsed
            never += 1
        else:
            delay = float(row['timeLoss']) + float(row['departDelay'])
        done = float(row['arrival']) >= 0 and row.get('vaporized','') in ('','end')
        unfinished += not done
        if delay < 0 or delay > elapsed + 1e-6:
            raise ValueError('invalid delay bounds')
        lower += delay
        upper += elapsed if not done or car in lifted else delay
    result = json.loads((folder/'result.json').read_text())
    for name,expected_hash in result['outputs'].items():
        if output_digest(folder/name) != expected_hash:
            raise ValueError('completed raw output changed')
    events = [json.loads(line) for line in (folder/'stands.jsonl').read_text().splitlines()]
    if (len(events) != result['stand_events'] or
            len({r['car'] for r in events}) != result['stand300'] or
            any(r['car'] not in expected or r['end']-r['start'] < 300 for r in events)):
        raise ValueError('stand totals or intervals disagree')
    return dict(status='VERIFIED SOFTWARE TEST', runs_preserve_source=True,
                scheduled=n, stand300=result['stand300'], stand_events=result['stand_events'],
                lifts=result['lifts'], lifted_cars=len(lifted), not_finished=unfinished,
                never_entered=never, delay_lower_s=lower/n, delay_upper_s=upper/n,
                seconds=result['seconds'], simulator_peak_kib=result['simulator_peak_kib'])


def describe(output):
    rows = [json.loads(path.read_text()) for path in sorted(output.glob('*/verified.json'))]
    if not rows:
        return
    names = ('run','learned_day','seed','scheduled','stand300','stand_events','lifts','lifted_cars','not_finished',
             'never_entered','delay_lower_s','delay_upper_s','seconds','simulator_peak_kib')
    temporary = output/'mornings.csv.part'
    with temporary.open('w') as stream:
        writer = csv.DictWriter(stream,names,extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(output/'mornings.csv')
    result = dict(status='VERIFIED SOFTWARE TEST', count=len(rows),
                  interpretation='Five learned days with three seeds; dependent runs, descriptive only; no limit proposed')
    for key in ('stand300','lifts','delay_lower_s','delay_upper_s'):
        values = [r[key] for r in rows]
        mean = statistics.mean(values)
        result[key] = dict(min=min(values),max=max(values),mean=mean,
                           sample_sd=statistics.stdev(values) if len(values)>1 else None,
                           cv=statistics.stdev(values)/mean if len(values)>1 and mean else None)
    def correlation(key):
        x,y = [r['stand300'] for r in rows],[r[key] for r in rows]
        if len(x)<2 or len(set(x))<2 or len(set(y))<2:
            return None
        return statistics.correlation(x,y)
    groups = {}
    for row in rows:
        day = row.get('learned_day',int(row['run'].rsplit('_',1)[1]))
        groups.setdefault(day,[]).append(row)
    result['by_learned_day'] = {}
    result['between_learned_day_means'] = {}
    for key in ('stand300','lifts','delay_lower_s','delay_upper_s'):
        means = []
        for day,items in sorted(groups.items()):
            values = [row[key] for row in items]
            result['by_learned_day'].setdefault(day,dict(cases=len(items)))[key] = dict(
                min=min(values),max=max(values),mean=statistics.mean(values))
            means.append(statistics.mean(values))
        result['between_learned_day_means'][key] = dict(min=min(means),max=max(means),
            mean=statistics.mean(means),sample_sd=statistics.stdev(means) if len(means)>1 else None)
    result['pearson_stand_lifts'] = correlation('lifts')
    result['pearson_stand_delay_lower'] = correlation('delay_lower_s')
    save(output/'summary.json',result)
    print('saved',len(rows),'cases;',len(groups),'learned days; stand range',
          result['stand300']['min'],result['stand300']['max'],'lift range',
          result['lifts']['min'],result['lifts']['max'],flush=True)


def main():
    import re
    parser = argparse.ArgumentParser()
    parser.add_argument('--data',type=Path,default=Path('../../data'))
    parser.add_argument('--output',type=Path,default=HERE.relative_to(Path.cwd())/'spread')
    parser.add_argument('--city',type=Path,default=HERE.relative_to(Path.cwd())/'evidence_final/city')
    parser.add_argument('--limit',type=int,default=15)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    runs = [f'day_{day:03}' for day in range(16,21)]
    runs += [f'chance{chance}_{day}' for chance in (1000,2000) for day in range(16,21)]
    for run in runs[:args.limit]:
        source = args.data/'learned/D_s42'/run
        # Chance directories share the corresponding learned day's fixed routes.
        day = int(run.rsplit('_',1)[1])
        routes = args.data/f'learned/D_s42/day_{day:03}/routes.rou.xml'
        net = args.data/'v25p/working.net.xml.gz'
        with (source/'tripinfo.xml').open() as stream:
            header = stream.read(5000)
        def value(key):
            return re.search(rf'<{key} value="([^"]+)"',header)[1]
        begin,end,seed,lift = float(value('begin')),float(value('end')),int(value('seed')),float(value('time-to-teleport'))
        fingerprint = dict(method='pipe',net=digest(net),routes=digest(routes),source_trip=digest(source/'tripinfo.xml'),
                           source_log=digest(source/'sumo.log'),
                           source_routes=digest(source/'vehroute.xml') if (source/'vehroute.xml').exists() else None,
                           code={p.name:digest(p) for p in (HERE/'counter.py',HERE/'probe.cpp',HERE/'stand_probe',HERE/'spread.py',HERE/'validate.py')})
        folder = args.output/run
        folder.mkdir(exist_ok=True)
        verified = folder/'verified.json'
        if verified.exists():
            saved = json.loads(verified.read_text())
            if saved['inputs'] != fingerprint:
                raise ValueError('completed spread inputs changed')
            for name,expected in saved['retained'].items():
                if digest(folder/name) != expected:
                    raise ValueError('completed spread output changed')
            for name in ('edges.xml','vehroute.xml','tripinfo.xml'):
                if (folder/name).exists():
                    (folder/name).unlink()
            print(run,'resumed',flush=True)
            describe(args.output)
            continue
        reuse = run == 'day_016' and (args.city/'validation.json').exists()
        work = args.city/'pipe' if reuse else folder
        if (folder/'inputs.json').exists():
            if json.loads((folder/'inputs.json').read_text()) != fingerprint:
                raise ValueError('partial spread inputs changed')
        else:
            if (folder/'result.json').exists():
                raise ValueError('partial result lacks an input fingerprint')
            save(folder/'inputs.json',fingerprint)
        if reuse:
            validation = json.loads((args.city/'validation.json').read_text())
            if not validation['passed']:
                raise ValueError('city comparison failed')
            observed = json.loads((work/'result.json').read_text())['inputs']['code']
            if any(observed[key] != fingerprint['code'][key] for key in ('counter.py','probe.cpp','stand_probe')):
                raise ValueError('city observer changed')
        if not (work/'result.json').exists():
            total = sum(p.stat().st_size for p in HERE.rglob('*') if p.is_file())
            if total > 280_000_000:
                raise RuntimeError('not enough of the 400 MB output budget remains')
            command = sumo_command(net,routes,work,begin,end,300,seed,lift)
            if run.startswith('chance'):
                # Match the source's tripinfo-only devices; do not add route devices.
                for option in ('-a','--vehroute-output','--vehroute-output.exit-times',
                               '--vehroute-output.write-unfinished'):
                    index = command.index(option)
                    del command[index:index+2]
            execute(command,work,begin,end,method='pipe')
        summary = metrics(work,source,end)
        if reuse:
            for name in ('stands.jsonl','outside.json','sumo.log','command.json','result.json'):
                (folder/name).write_bytes((work/name).read_bytes())
        summary.update(run=run,learned_day=day,seed=seed,begin=begin,end=end,
                       teleport_s=lift,inputs=fingerprint,
                       routes_exit_times_checked=(source/'vehroute.xml').exists())
        summary['retained'] = {name:digest(folder/name) for name in
                               ('stands.jsonl','outside.json','sumo.log','command.json','result.json','inputs.json')}
        save(verified,summary)
        print(run,summary['stand300'],'stand cars;',summary['lifts'],'lifts;',round(summary['delay_lower_s'],3),
              'lower delay seconds;',summary['seconds'],'wall seconds',flush=True)
        describe(args.output)
        if not reuse:
            for name in ('edges.xml','vehroute.xml','tripinfo.xml'):
                if (folder/name).exists():
                    (folder/name).unlink()


if __name__ == '__main__':
    main()
