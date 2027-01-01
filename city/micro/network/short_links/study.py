"""Run the declared SOFTWARE TEST workflow sequentially."""

import argparse
from pathlib import Path
from common import HERE, Network
import inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--stage', choices=('inventory', 'draw', 'run', 'demand', 'audit', 'all'), default='all')
    parser.add_argument('--resume', action='store_true', help='continue an interrupted demand stage')
    args = parser.parse_args()
    if args.resume and args.stage != 'demand':
        parser.error('--resume requires --stage demand')
    out, work = HERE / 'evidence', HERE / '.work'
    out.mkdir(exist_ok=True)
    work.mkdir(exist_ok=True)
    if args.stage in ('inventory', 'all'):
        net = Network(args.data / 'v25p/working.net.xml.gz')
        inventory.prepare(net, args.data, out, work)
        del net
    if args.stage in ('draw', 'all'):
        import drawing
        drawing.prepare(args.data, out, work)
    if args.stage in ('run', 'all'):
        import trials
        trials.run(args.data, out, work)
    if args.stage == 'demand':
        import trials
        trials.demand(args.data, out, work, resume=args.resume)
    if args.stage in ('audit', 'all'):
        import audit
        import figures
        audit.audit(args.data, out, work)
        figures.figures(out, work)


if __name__ == '__main__':
    main()
