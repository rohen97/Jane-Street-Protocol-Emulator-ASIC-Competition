#!/bin/sh
# Compare the legacy core under the same enable. The wrapper and new engines
# are separate designs. Their behavior is exercised at the chip pins.
set -eu
work=$(mktemp -d)
trap 'rm -f "$work/reference.v" "$work/current.v"; rmdir "$work"' EXIT
git show d241c844093398f813483114b919e2b435b98076:src/project.v > "$work/reference.v"
# Remove only the two permanently low outputs. In V2 the wrapper owns them.
sed -i 's/,uio_out,uio_oe//; /^assign uio_o/d' "$work/reference.v"
sed -n '/^module rohen_byte_engine /,$p' src/project.v > "$work/current.v"
cd "$work"
yosys -Q -p '
    read_verilog reference.v
    rename tt_um_rohen_engine reference
    read_verilog current.v
    proc
    memory_map
    opt
    equiv_make reference rohen_byte_engine comparison
    prep -top comparison
    async2sync
    opt_clean
    equiv_simple
    equiv_induct -seq 1
    equiv_status -assert
'
