#!/bin/sh
# Rebuild the reference from its full commit ID, with no checkout changes.
set -eu
root=$(git rev-parse --show-toplevel)
cd "$root"
out=${1:?output directory required}
mkdir -p "$out/original" "$out/stress"
out=$(cd "$out" && pwd)
frozen=3d2522c7ef170dfe9fcaf1409e60b6638f5f2b85
git show "$frozen:src/project.v" > "$out/source.v"
sed -e 's/tt_um_rohen_engine/frozen_v4/g' -e 's/rohen_pin_engine/pin_v4/g' \
    -e 's/rohen_byte_engine/byte_v4/g' "$out/source.v" > "$out/reference.v"
sed 's/frozen_v2/frozen_v4/' bench/v4/pair.v > "$out/pair.v"
python3 -B bench/v4/inputs.py > "$out/programs"
if [ "$#" -eq 1 ]; then
    set -- src/project.v
elif [ "$#" -eq 3 ]; then
    python3 -B bench/v5/models.py "$2" "$3" "$out"
    set -- "$2" "$out/cells.v"
else
    echo "Use OUT [NETLIST TYPICAL_LIBERTY]" >&2
    exit 1
fi
verilator --cc --exe --build -j 2 --top-module pair --Mdir "$out/build" \
    -Wno-fatal "$out/pair.v" "$@" "$out/reference.v" "$root/bench/v5/campaign.cpp"
for group in original stress; do
    (cd "$out/$group" && ../build/Vpair "$group" < ../programs)
done
python3 -B bench/v5/score.py "$out"
python3 -B bench/v4/phase.py "$out/original"
