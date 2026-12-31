# rerun build.py from the already converted raw map (skips steps 1-3); used while developing
cd /home/user/City-traffic/city/micro/network/working_v2
export PYTHONDONTWRITEBYTECODE=1 S=/tmp/claude-0/s/745594638849/scratchpad
export EXTRA_PYTHON_LIBS=$S/overture/lib
nice python3 build.py --roads $S/osm/roads.json --relations $S/osm/relations.json --bench $S/diag2/bench/net.xml.gz --trips $S/diag2/bench/trips_100.rou.xml --overture $S/diag2/demand/osm_dl --buildings $S/dev/streets/buildings/ub_buildings.parquet --places $S/osm/places.json --out $S/dev/streets/v24 "$@"
