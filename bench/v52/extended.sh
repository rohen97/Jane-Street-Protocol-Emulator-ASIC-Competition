#!/bin/bash
# Run from the repo root after audit.sh has generated OUT/full.json.
# Optional VPI acceleration for long binary functional pin replays.
set -eu
out=${1:?audit directory}
inc=${2:-/usr/include/iverilog}
dir=$out/vpi
mkdir -p "$dir"
python3 -B bench/v52/logic.py "$out/full.json" --vpi > "$dir/logic.inc"
g++ -std=c++17 -fPIC -shared -O1 -I"$inc" -I"$dir" bench/v52/vpi.cpp -o "$dir/functional.vpi"
printf '%s\n' '#!/bin/sh' "exec $(command -v vvp) -M $dir -m functional \"\$@\"" > "$dir/vvp"
chmod +x "$dir/vvp"
export PATH=$dir:$PATH
export V4_PROTOCOL_CSV=$dir/protocols.csv
dut=bench/v52/adapter.v
python3 -B test/v51.py --v52 "$dut"
for suite in paired reactive recovery guard resilience fine presence buffered i2c stress; do
    args=()
    if [ "$suite" = i2c ]; then args=(--csv "$dir/i2c.csv"); fi
    python3 -B "test/v2_$suite.py" "${args[@]}" "$dut"
done
diff -u docs/verification/v2/i2c.csv "$dir/i2c.csv"
python3 -B test/v2_buffered.py --subset "$dut"
python3 -B test/v2_stress.py --seed 271828 --cases 512 "$dut"
python3 -B test/v4_protocol.py "$dut"
diff -u bench/v4/results/protocols.csv "$dir/protocols.csv"
python3 -B test/v5_edges.py "$dut"
python3 -B test/v5_pulse.py "$dut"
