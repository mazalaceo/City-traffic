#!/bin/sh
set -eu
probe_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
sumo_root=$(python3 -c 'import sumo; print(sumo.SUMO_HOME)')
sumo_deps=$(dirname -- "$sumo_root")/sumo_data/.libs
for source in probe isolate; do
    g++ -std=c++17 -O1 -I"$sumo_root/include" "$probe_dir/$source.cpp" \
        -L"$sumo_root/lib64" -lsumocpp -lz \
        -Wl,-rpath,"$sumo_root/lib64" -Wl,-rpath,"$sumo_deps" \
        -Wl,--disable-new-dtags -o "$probe_dir/$source"
done
echo "Built probe and isolate using installed SUMO"
