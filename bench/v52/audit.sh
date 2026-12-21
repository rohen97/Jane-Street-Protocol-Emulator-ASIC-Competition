#!/bin/sh
# Zero-delay gate cross-check using all 3317 mapped register equations.
# Run bench/v5/run.sh OUT on RTL first. Requires absolute paths (no spaces).
set -eu
rtl=$1
out=$2
net=$3
lib=$4
mkdir -p "$out/build"
cp "$rtl/programs" "$out/"
python3 -B bench/v5/models.py "$net" "$lib" "$out"
yosys -qp "read_verilog $out/cells.v $net; hierarchy -top tt_um_rohen_engine; proc; flatten; opt_clean; write_json $out/full.json"
python3 -B bench/v52/logic.py "$out/full.json" > "$out/logic.inc"
g++ -O1 -I"$out" -c bench/v52/packed.cpp -o "$out/packed.o"
verilator --cc --exe --build -j 2 --top-module pair --Mdir "$out/build" \
  -CFLAGS -DCHECK_ROUTED -Wno-fatal "$rtl/pair.v" src/project.v "$rtl/reference.v" \
  "$PWD/bench/v5/campaign.cpp" "$out/packed.o"
for group in original stress; do
  mkdir -p "$out/$group"
  (cd "$out/$group" && ../build/Vpair "$group" < ../programs)
  for kind in cases pins;do cmp "$rtl/$group/$kind.csv" "$out/$group/$kind.csv"; done
done
for version in v52 v51;do
  python3 -B bench/v51/grid.py "$out" "$version"
done

# Use one lane without resetting it between attempts.
mkdir -p "$out/stream"
g++ -std=c++17 -O2 -DMAPPED bench/v52/replay.cpp "$out/packed.o" -o "$out/stream/check"
python3 -B bench/v52/schedule.py > "$out/stream/inputs"
(cd "$out/stream" && ./check < inputs)
for group in mixed fixed mixed-events fixed-events boundary ps2;do
  gzip -dc "bench/v52/results/$group.csv.gz" | cmp - "$out/stream/$group.csv"
done
