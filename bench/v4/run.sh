#!/bin/sh
# Use a full clone. Only scratch copies are renamed to isolate V2 from V3.
set -eu
root=$(git rev-parse --show-toplevel)
cd "$root"
out=${1:?supply an output directory}
mkdir -p "$out"
out=$(cd "$out" && pwd)
git diff --exit-code 80a4909 -- src info.yaml
V4_PROTOCOL_CSV="$out/protocols.csv" python3 -B test/v4_protocol.py
git show 39bdc825d8bec9927d6c1c0b5914cf6961c423fc:src/project.v |
    sed -e 's/tt_um_rohen_engine/frozen_v2/g' -e 's/rohen_pin_engine/pin_v2/g' -e 's/rohen_byte_engine/byte_v2/g' > "$out/v2.v"
python3 -B bench/v4/inputs.py > "$out/programs"
verilator --cc --exe --build -j 2 --top-module pair --Mdir "$out/build" \
    -Wno-fatal bench/v4/pair.v src/project.v "$out/v2.v" "$root/bench/v4/campaign.cpp"
(cd "$out" && ./build/Vpair < programs)
python3 -B bench/v4/audit.py "$out"
python3 -B bench/v4/phase.py "$out"
python3 -B bench/v4/search.py "$out"
python3 -B bench/v4/active.py "$out"
