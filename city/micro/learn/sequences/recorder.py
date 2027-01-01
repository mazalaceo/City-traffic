"""Adapter for the supplied, unchanged pipe counter; no driving commands."""
import gzip
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from city.micro.learn.stands.counter import PipeReader, pipe_events, read_trip
from city.micro.learn.sequences.common import atomic


def finish(folder):
    folder = Path(folder)
    with gzip.open(folder / 'tripinfo.xml.gz', 'rb') as stream:
        trips = read_trip(stream)
    events = pipe_events(folder / 'spans.tsv', folder / 'sumo.log', trips)
    atomic(folder / 'standing.json', sorted({r['car'] for r in events}))
    with gzip.open(folder / 'stands.jsonl.gz', 'wt') as stream:
        for row in events:
            stream.write(json.dumps(row, sort_keys=True) + '\n')
    (folder / 'spans.tsv').unlink()
    (folder / 'fcd.pipe').unlink(missing_ok=True)


if __name__ == '__main__':
    folder, begin, end = Path(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
    with open(folder / 'spans.tsv', 'w') as out, open(folder / 'fcd.pipe', 'rb') as incoming:
        reader = PipeReader(out, begin, end)
        while block := incoming.read(65536):
            reader.parser.Parse(block, False)
        reader.finish()
