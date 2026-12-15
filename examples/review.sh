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

printf '\n5. Can a sensor send one bad reading on command?\n'
python3 -B test/v2_assembler.py
python3 -B test/v2_reactive.py

printf '\n6. What was in the fourth reply?\n'
python3 -B test/v2_paired.py --jobs 2

printf '\n7. Can I read an entire sensor frame after it has finished?\n'
python3 -B test/v2_buffered.py

printf '\n8. What if an I2C sensor holds the clock or refuses a byte?\n'
log=$(mktemp)
trap 'rm -f "$log"' EXIT
python3 -B test/v2_i2c.py --csv "$log"
diff -u docs/verification/v2/i2c.csv "$log"

printf '\n9. Can the reply and trigger arrive on their last possible clocks?\n'
python3 -B test/v2_stress.py
