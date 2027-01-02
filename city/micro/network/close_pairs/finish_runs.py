"""Continue bounded evaluation batches until all fixed seeds are complete."""
import subprocess
import sys
from pathlib import Path


def main():
    script=Path(__file__).with_name('evaluate.py')
    while True:
        code=subprocess.run([sys.executable,str(script)]).returncode
        if code!=75:
            return code


if __name__=='__main__':
    raise SystemExit(main())
