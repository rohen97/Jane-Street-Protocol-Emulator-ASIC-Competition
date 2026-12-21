#!/bin/sh
# Run from the repository root. OUT must be a scratch directory.
set -eu
mkdir -p "$1"
out=$(cd "$1" && pwd)
shift
case $# in
  0) set -- src/project.v ;;
  2) python3 -B bench/v5/models.py "$1" "$2" "$out"
     set -- "$1" "$out/cells.v" ;;
  *) echo "run.sh OUT [NETLIST TYPICAL_LIBERTY]" >&2; exit 1 ;;
esac
verilator --cc --exe --build -j 2 --top-module tt_um_rohen_engine --Mdir "$out/build" \
  -Wno-fatal "$@" "$PWD/bench/v52/replay.cpp"
python3 -B bench/v52/schedule.py > "$out/inputs"
(cd "$out" && ./build/Vtt_um_rohen_engine < inputs)
