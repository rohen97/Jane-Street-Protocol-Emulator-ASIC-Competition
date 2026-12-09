# Programmable protocol emulator

See the [design provenance and evolution record](docs/provenance.md) for upstream credits, design influences and verified changes.

Tiny Tapeout IHP CMOS5L prototype for the Jane Street ASIC competition. The 16-byte programmable engine can transmit UART frames and wait for a synchronized input with a deadline. It captures an 8-bit run timestamp on match or timeout.

The routed prototype fits **8×4 tiles at 50 MHz** and passes Tiny Tapeout precheck and gate-level simulation. One clock-buffer fanout violation remains open. [Verification report](docs/physical-results.md) · [Download the verified layout](https://github.com/rohen97/protocol-emulator-asic/releases/tag/prototype-8x4-40dde8f)

The [AS5040 handshake benchmark](bench/as5040/README.md) compares a three-byte ASIC program with a 20-byte RP2040 PIO program at the same clock rate. It includes exact-deadline replies, silence and measured response latency on the released gate netlist.

Run the RTL regression from this directory with Icarus Verilog:

    iverilog -g2012 -s smoke -o smoke.vvp src/project.v test/smoke.v
    vvp smoke.vvp

The regression covers two UART frames, an early match, a deadline match, and timeout.
