"""One-second stand counters. No driving commands are sent to SUMO."""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import time
from xml.parsers import expat
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from simulate import sumo_command


def digest(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def save(path, value):
    path = Path(path)
    # Flush referenced outputs before publishing any completion record.
    for sibling in path.parent.iterdir():
        if sibling.is_file() and not sibling.is_symlink():
            with sibling.open('rb') as stream:
                os.fsync(stream.fileno())
    temporary = path.with_suffix(path.suffix + '.part')
    with temporary.open('w') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)
    parent = path.parent.resolve()
    stop = HERE if parent == HERE or HERE in parent.parents else parent
    while True:
        directory = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        if parent == stop:
            break
        parent = parent.parent


def lifts(path):
    result = []
    for line in Path(path).read_text().splitlines():
        match = re.search(r"Teleporting vehicle '([^']+)'.*time=([0-9.]+)", line)
        if "Teleporting vehicle '" in line and match is None:
            raise ValueError('missing or invalid teleport time')
        if match:
            result.append((match[1], float(match[2].rstrip('.')), re.sub(r'time=[0-9.]+', 'time=', line)))
    return result


class PipeReader:
    """Spool slow road spans, not a full recording; resolve lifts after SUMO closes."""
    def __init__(self, stream, begin, end):
        self.stream, self.expected, self.end = stream, begin, end
        self.active, self.seen = {}, set()
        self.time = None
        self.parser = expat.ParserCreate()
        self.parser.StartElementHandler = self.start
        self.parser.EndElementHandler = self.stop

    def close(self, car, why, at):
        start, last, road = self.active.pop(car)
        self.stream.write(f'{car}\t{start}\t{last}\t{road}\t{at}\t{why}\n')

    def start(self, tag, attrs):
        if tag == 'timestep':
            self.time = float(attrs['time'])
            if self.time != self.expected:
                raise ValueError('missing or out-of-order FCD step')
            self.expected += 1
            self.seen = set()
        elif tag == 'vehicle':
            car, speed = attrs['id'], float(attrs['speed'])
            if car in self.seen or not math.isfinite(speed) or speed < 0:
                raise ValueError('invalid FCD car or speed')
            self.seen.add(car)
            road = attrs['lane'].rsplit('_', 1)[0]
            if speed < 0.1:
                if car in self.active and self.active[car][2] != road:
                    self.close(car, 'road', self.time)
                if car not in self.active:
                    self.active[car] = [self.time, self.time, road]
                self.active[car][1] = self.time
            elif car in self.active:
                self.close(car, 'drove on', self.time)

    def stop(self, tag):
        if tag == 'timestep':
            for car in list(self.active.keys() - self.seen):
                self.close(car, 'missing', self.time)

    def finish(self):
        self.parser.Parse(b'', True)
        if self.expected != self.end:
            raise ValueError('truncated FCD window')
        for car in list(self.active):
            self.close(car, 'end of window', self.end)


def pipe_events(raw, log, trip):
    """Merge road spans, splitting at all lifts, including same-step reinsertion."""
    times = {}
    for car, t, _ in lifts(log):
        times.setdefault(car, []).append(t)
    active, result = {}, []

    def finish(car, at, why):
        s = active.pop(car, None)
        if s and s['end'] - s['start'] >= 300:
            result.append(dict(car=car, **s, closed_at=at, ended_by=why))

    with open(raw) as stream:
        for car, a, b, road, at, why in csv.reader(stream, delimiter='\t'):
            a, b, at = float(a), float(b), float(at)
            # A preceding road span can be open when this road starts at a lift.
            for t in times.get(car, []):
                if car in active and active[car]['end'] < t <= a:
                    finish(car, t, 'lifted')
            cuts = [t for t in times.get(car, []) if a <= t <= b]
            cursor = a
            for stop in cuts + [b + 1]:
                last = min(b, stop - 1)
                if last >= cursor:
                    if car not in active:
                        active[car] = dict(start=cursor, end=last, road_start=road, road_end=road)
                    else:
                        active[car].update(end=last, road_end=road)
                if stop <= b:
                    finish(car, stop, 'lifted')
                cursor = stop
            if why != 'road':
                if why == 'missing':
                    why = ('lifted' if at in times.get(car, []) else
                           'drove on' if float(trip[car]['arrival']) == at else 'removed')
                finish(car, at, why)
    if active:
        raise ValueError('unclosed road spans')
    return result


def read_events(path):
    rows = []
    with open(path) as stream:
        for car, a, b, first, last, at, why in csv.reader(stream, delimiter='\t'):
            rows.append(dict(car=car, start=float(a), end=float(b), road_start=first,
                             road_end=last, closed_at=float(at), ended_by=why))
    return rows


def read_trip(path):
    result = {}
    for _, item in ET.iterparse(path):
        if item.tag == 'tripinfo':
            if item.get('id') in result:
                raise ValueError('duplicate trip')
            result[item.get('id')] = dict(item.attrib)
            item.clear()
    return result


def execute(command, folder, begin, end, method='libsumo', timeout=1190):
    """Run an existing sumo_command unchanged, adding read-only observation."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if not (0 < timeout <= 1190) or end <= begin or int(end - begin) != end - begin:
        raise ValueError('invalid time window or wall limit')
    if begin != int(begin) or end != int(end):
        raise ValueError('whole-second window boundaries required')
    if method not in ('plain', 'pipe', 'libsumo'):
        raise ValueError('unknown method')
    # One observer per directory. Failed attempts remain visibly incomplete.
    if (folder / 'result.json').exists():
        raise FileExistsError('completed run: use resume validation before reuse')
    memory = subprocess.check_output(['free', '-m'], text=True)
    if int(memory.splitlines()[1].split()[-1]) < 4000:
        raise RuntimeError('less than 4000 MB available')
    (folder / 'memory_before.txt').write_text(memory)
    command = list(map(str, command))
    for option in ('--step-length', '--threads'):
        if option in command and float(command[command.index(option) + 1]) != 1:
            raise ValueError('one thread and one-second steps required')
    raw = folder / 'spans.tsv'
    args = command
    if method == 'libsumo':
        args = [str(HERE / 'stand_probe'), str(raw), *command]
    fifo = folder / 'fcd.pipe'
    if method == 'pipe':
        if fifo.exists():
            fifo.unlink()
        os.mkfifo(fifo)
        if '--precision' in args:
            index = args.index('--precision')
            del args[index:index+2]
        args += ['--fcd-output', str(fifo), '--fcd-output.attributes', 'id,speed,lane',
                 '--precision', '17']
    save(folder / 'command.json', args)
    started = time.monotonic()
    # The timeout owns a process group so only this run is stopped on failure.
    with open(folder / 'console.txt', 'wb') as console:
        proc = subprocess.Popen(args, stdout=console,
                                stderr=console, start_new_session=True)
        def expired(signum, frame):
            raise TimeoutError('simulation exceeded wall-clock limit')
        previous = signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, timeout)
        try:
            if method == 'pipe':
                with raw.open('w') as stream, fifo.open('rb') as incoming:
                    reader = PipeReader(stream, begin, end)
                    while block := incoming.read(65536):
                        reader.parser.Parse(block, False)
                    reader.finish()
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            if proc.returncode != 0:
                raise RuntimeError('SUMO failed: see console.txt')
        except BaseException:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            raise
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
    if fifo.exists():
        fifo.unlink()
    trip = read_trip(folder / 'tripinfo.xml')
    events = (read_events(raw) if method == 'libsumo' else
              pipe_events(raw, folder / 'sumo.log', trip) if method == 'pipe' else [])
    events.sort(key=lambda r: (r['car'], r['start']))
    with open(folder / 'stands.jsonl', 'w') as stream:
        for row in events:
            stream.write(json.dumps(row, sort_keys=True) + '\n')
    outside = []
    for car, row in trip.items():
        delay = float(row['departDelay'])
        if delay > 0 or float(row['depart']) < 0:
            outside.append(dict(car=car, seconds=delay, never_entered=float(row['depart']) < 0))
    save(folder / 'outside.json', outside)
    result = dict(status='VERIFIED SOFTWARE TEST', method=method, begin=begin, end=end,
                  seconds=round(time.monotonic() - started, 3),
                  simulator_peak_kib=usage.ru_maxrss,
                  observer_process_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  stand300=len({r['car'] for r in events}), stand_events=len(events),
                  stand300_ids=sorted({r['car'] for r in events}), scheduled=len(trip),
                  outside_cars=len(outside), never_entered=sum(r['never_entered'] for r in outside),
                  lifts=len(lifts(folder / 'sumo.log')))
    if method == 'plain':
        result.update(stand300=None, stand_events=None, stand300_ids=None)
    result['outputs'] = {name: digest(folder / name) for name in
                         ('tripinfo.xml', 'sumo.log', 'stands.jsonl', 'outside.json')}
    save(folder / 'result.json', result)
    if raw.exists():
        raw.unlink()
    return result


def run_sumo(net, route_file, day_dir, begin, end, slice_s, seed, teleport_s,
             method='libsumo', timeout=1190):
    """Same positional inputs as learn.simulate.sumo_command; returns elapsed seconds."""
    Path(day_dir).mkdir(parents=True, exist_ok=True)
    command = sumo_command(net, route_file, day_dir, begin, end, slice_s, seed, teleport_s)
    return execute(command, day_dir, begin, end, method, timeout)['seconds']
