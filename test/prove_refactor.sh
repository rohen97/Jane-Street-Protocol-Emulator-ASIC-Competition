#!/bin/sh
# Compare the checked-out RTL with the exact source of the fanout-fixed layout.
# Run from the repository root with Git history and Yosys installed.
set -eu
work=$(mktemp -d)
trap 'rm -f "$work/reference.v" "$work/current.v"; rmdir "$work"' EXIT
git show d241c844093398f813483114b919e2b435b98076:src/project.v > "$work/reference.v"
cp src/project.v "$work/current.v"
cd "$work"
yosys -Q -p '
    read_verilog reference.v
    rename tt_um_rohen_engine reference
    read_verilog current.v
    proc
    memory_map
    opt
    equiv_make reference tt_um_rohen_engine comparison
    prep -top comparison
    async2sync
    opt_clean
    equiv_simple
    equiv_induct -seq 1
    equiv_status -assert
'
