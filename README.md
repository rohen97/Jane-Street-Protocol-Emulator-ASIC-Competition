# Programmable protocol emulator

See the [design provenance and evolution record](docs/provenance.md) for upstream credits, design influences and verified changes.

Tiny Tapeout IHP CMOS5L prototype for the Jane Street ASIC competition. The 16-byte programmable engine can transmit UART frames and wait for a synchronized input with a deadline. It captures an 8-bit run timestamp on match or timeout.

Run the RTL regression from this directory with Icarus Verilog:

    iverilog -g2012 -s smoke -o smoke.vvp src/project.v test/smoke.v
    vvp smoke.vvp

The regression covers two UART frames, an early match, a deadline match, and timeout. Generic Yosys synthesis produced 476 cells. Physical fit and timing remain unverified.
