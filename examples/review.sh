#!/bin/sh
# Run from any directory with Python 3.10+ and Icarus Verilog on PATH.
set -eu
cd "$(dirname "$0")/.."

printf '\n1. Can a pass hide three timeouts?\n'
sh examples/run.sh

printf '\n2. Can I give a late reply a distinct timestamp?\n'
python3 -B tools/plan_probe.py
python3 -B test/program_matrix.py
python3 -B tools/decode_retry.py --late 79 9 1281

printf '\n3. Can I reproduce and catch a corrupted sensor reading?\n'
python3 -B test/sent_replay.py

printf '\n4. What if the sensor runs on a different clock?\n'
python3 -B test/sent_clock.py
