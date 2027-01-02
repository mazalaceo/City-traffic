#!/bin/sh
set -eu
folder=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
sumo_root=$(python3 -c 'import sumo; print(sumo.SUMO_HOME)')
sumo_deps=$(dirname -- "$sumo_root")/sumo_data/.libs
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
if [ "$#" -eq 0 ]; then set -- probe isolate; fi
for name in "$@"; do
    source="$folder/$name.cpp"
    g++ -std=c++17 -O1 -I"$sumo_root/include" "$source" \
        -L"$sumo_root/lib64" -lsumocpp -lz \
        -Wl,-rpath,"$sumo_root/lib64" -Wl,-rpath,"$sumo_deps" \
        -Wl,--disable-new-dtags -o "$folder/work/$name"
done
printf 'Built serial probe and existing isolated-path check.\n'
