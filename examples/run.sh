#!/bin/sh
# Load each program through the same simulated host pins.
set -eu
build=$(mktemp -d)
trap 'rm -f "$build/image.hex" "$build/uart" "$build/probe" "$build/probe.log"; rmdir "$build"' EXIT

python3 tools/assemble.py examples/uart.asm "$build/image.hex"
iverilog -g2012 -s smoke -o "$build/uart" src/project.v test/smoke.v
vvp "$build/uart" "+UART_HEX=$build/image.hex"
iverilog -g2012 -s probe_tb -o "$build/probe" src/project.v bench/as5040/probe_tb.v

probe_image() {
    python3 tools/assemble.py "examples/$1.asm" "$build/image.hex"
    (cd bench/as5040 && vvp "$build/probe" "+RETRY_HEX=$build/image.hex" \
        +RETRY +REPLY_NS=20 "+REPLY_ON=$2") > "$build/probe.log"
    grep -qx "REQUESTS $2" "$build/probe.log"
    grep -qx "OBS 1 $3 $4 $5" "$build/probe.log"
    release=$(awk '/^EDGE .* 1$/ {last=$2} END {print last}' "$build/probe.log")
    test "$release" = "$6"
}

# The decoder receives only the host-visible stamp, status and observation time.
diagnose() {
    stamp=$(awk '/^OBS / {print $3}' "$build/probe.log")
    status=$(awk '/^HOST / {print $2}' "$build/probe.log")
    edges=$(awk '/^HOST / {print $3}' "$build/probe.log")
    decoded=$(python3 tools/decode_retry.py "$stamp" "$status" "$edges")
    test "$decoded" = "attempt=$1 timeouts=$(( $1 - 1 )) sample=3"
    printf 'Success, timestamp %s -> %s\n' "$stamp" "$decoded"
}

# Arguments are program, reply attempt, stamp, capture, first and final release (ns).
probe_image diagnostic 1 17 120 160 160
diagnose 1
probe_image diagnostic 4 77 2520 200 2560
diagnose 4
probe_image retry 4 81 2640 200 2680
baseline=$release
probe_image fast_retry 4 69 2280 200 2320
printf 'Fourth request completed in %s ns vs %s ns from first select. Saved %s ns.\n' \
    "$release" "$baseline" "$((baseline - release))"
