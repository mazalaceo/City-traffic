"""Build and run one paired experiment at a time."""
import argparse
import subprocess
from pathlib import Path

from patches import build, CHANGES, runfiles

SEEDS = (42, 43, 44)


def run(directory, sides):
    for side in sides:
        net = directory / (side + '.net.xml')
        for seed in SEEDS:
            dest = directory / side / str(seed)
            opts = runfiles.sumo_options(dest, net, [directory / 'cars.rou.xml'], seed, 3600)
            cmd = [runfiles.sumo_binary(), *opts, '--vehroute-output.exit-times', 'true', '--threads', '1']
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=1190)
            if result.returncode:
                raise ValueError(result.stderr[-1500:])
            last = runfiles.summary(dest)[-1]
            print(side, seed, int(last['arrived']), 'finished', int(last['waiting']), 'waiting', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('work', type=Path)
    parser.add_argument('sites', type=int, nargs='*')
    parser.add_argument('--after-only', action='store_true', help='reuse an audited control')
    args = parser.parse_args()
    for site in args.sites or CHANGES:
        directory = args.work / str(site)
        print('Site', site, flush=True)
        build(site, directory)
        run(directory, ['after'] if args.after_only else ['before', 'after'])
