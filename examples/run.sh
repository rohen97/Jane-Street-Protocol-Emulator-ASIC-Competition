#!/bin/sh
# Run from the repository root. Images are loaded over the simulated host pins.
set -eu
build=$(mktemp -d)
trap 'rm -f "$build/uart.hex" "$build/retry.hex" "$build/uart" "$build/retry" "$build/retry.log"; rmdir "$build"' EXIT
python3 tools/assemble.py examples/uart.asm "$build/uart.hex"
python3 tools/assemble.py examples/retry.asm "$build/retry.hex"
iverilog -g2012 -s smoke -o "$build/uart" src/project.v test/smoke.v
vvp "$build/uart" "+UART_HEX=$build/uart.hex"
iverilog -g2012 -s probe_tb -o "$build/retry" src/project.v bench/as5040/probe_tb.v
(cd bench/as5040 && vvp "$build/retry" "+RETRY_HEX=$build/retry.hex" +RETRY +REPLY_NS=20 +REPLY_ON=4) > "$build/retry.log"
cat "$build/retry.log"
grep -qx 'REQUESTS 4' "$build/retry.log"
grep -qx 'OBS 1 81 2640 200' "$build/retry.log"
