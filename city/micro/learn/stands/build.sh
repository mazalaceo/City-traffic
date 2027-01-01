#!/bin/sh
set -eu
stand_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
sumo_root=$(python3 -c 'import sumo; print(sumo.SUMO_HOME)')
sumo_deps=$(dirname -- "$sumo_root")/sumo_data/.libs
g++ -std=c++17 -O2 -I"$sumo_root/include" "$stand_dir/probe.cpp" \
    -L"$sumo_root/lib64" -lsumocpp \
    -Wl,-rpath,"$sumo_root/lib64" -Wl,-rpath,"$sumo_deps" \
    -Wl,--disable-new-dtags -o "$stand_dir/stand_probe"
echo 'Built stand_probe with installed SUMO'
