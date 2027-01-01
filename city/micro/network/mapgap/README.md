# Map gap study
Results: [FINDINGS.md](FINDINGS.md). Rules and expectations written before the runs: [RULES.md](RULES.md).

Set `DATA` to a folder with `bench60/`, `v25p/`, `osm/` and `load60/{control,map}_s{42,7}` (made by `../working_v2`). Then, in this folder:

```
python3 routes.py ; python3 routes.py 42 ; python3 routes.py 7    # frozen routes on the new map, then drive them
python3 lifts.py --full                                          # who was lifted, where, first of each jam
python3 compare.py ; python3 cuts.py                             # what differs; cut out three places
python3 area.py record 42 ; python3 area.py read 42 ; python3 stands.py 42    # cars near the light, both maps
python3 lift_measure.py                                          # the made-up road
python3 -m pytest -q .
```

`local.py` runs the cut-outs. The version with one street cut undone does not load for `north` (two street pieces lose their neighbours);
it was not needed, because the cut-outs with the street cuts do not jam either. Runs go to `work/` (not in git).

## Very short road pieces (`short_exposure.py`)
Lifts per 100,000 passing cars at junctions that touch a road piece under 1 m / 1-5 m / 5-15 m / none under 15 m (all junctions, seeds 42 and 7; SOFTWARE TEST):
old map 14, 17 / 6, 0 / 15, 20 / 4, 7; new map with old trips (corrected 1 January 2027) 29, 19 / 0, 0 / 26, 22 / 8, 9; new map with building trips **123, 172 / 141, 135 / 88, 111 / 51, 61**.
Pieces under 5 m go with about 30 % of the lifts with building trips. A link, not a proof; the direct test is in `../junction_repair/RESULTS_v25p.md`.
