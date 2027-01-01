"""Run the six mixtures that did not fit in the first computing allowance.

Chief engineer's decision, 1 January 2027: the three hours were a limit on computer use, not a test rule.
The program that runs a case (mixtures.run_one), the plan, the seeds and the cases are unchanged, and this
second allowance was given because the planned list was incomplete, whatever the six results will be.
SOFTWARE TEST."""
import argparse
from pathlib import Path

import mixtures

CASES = [(offset, arm) for offset in (1000, 2000) for arm in mixtures.ARMS]
ALLOWANCE_S = 3 * 3600


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    data = parser.parse_args().data
    here = mixtures.HERE
    work, evidence = here / ".work/finish", here / "evidence/mixtures"
    work.mkdir(parents=True, exist_ok=True)
    net = mixtures.Network(data / "v25p/working.net.xml.gz")
    source = mixtures.routes(data / "learned/N_s7/day_020/routes.rou.xml", net)
    spent = 0.0
    for offset, arm in CASES:
        _, spent = mixtures.run_one(data, net, source, "N_s7", arm, offset, evidence, work, spent)
        mixtures.require(spent < ALLOWANCE_S, "second computing allowance used up")
    print(f"finished {len(CASES)} cases in {spent:.0f} s")


if __name__ == "__main__":
    main()
