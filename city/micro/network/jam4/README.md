# The fourth jam

Diagnosis only, SOFTWARE TEST. Read [RESULTS.md](RESULTS.md); the rules fixed beforehand are in
[PLAN.md](PLAN.md). The tools reuse those of `../jams3/`. Saved mornings are only read.

From the repository root (data in `/home/lane/data`, paths are at the top of `common.py`):

```sh
J=/tmp/claude-0/s/745594638849/scratchpad/dev/jam4   # big files stay outside the project
sumo_root=$(python3 -c 'import sumo; print(sumo.SUMO_HOME)'); deps=$(dirname $sumo_root)/sumo_data/.libs
g++ -std=c++17 -O1 -I$sumo_root/include city/micro/network/jams3/probe.cpp -L$sumo_root/lib64 -lsumocpp -lz \
    -Wl,-rpath,$sumo_root/lib64 -Wl,-rpath,$deps -Wl,--disable-new-dtags -o $J/probe
python3 city/micro/network/jam4/lifts.py      # table of all 60 logs, chooses the mornings
python3 city/micro/network/jam4/mapfacts.py   # map tables
python3 city/micro/network/jam4/replay4.py    # 6 replays, one at a time, about 30 minutes
python3 city/micro/network/jam4/look.py       # measures from the recordings
python3 city/micro/network/jam4/review_check.py  # second count by the reviewer
python3 -m pytest -q -p no:cacheprovider city/micro/network/jam4
```
