# Programmable protocol emulator

**[Read the competition write-up](docs/submission.md)** · [Run the assembler and examples](examples/README.md) · [Architecture and instruction set](docs/info.md) · [Physical sign-off](docs/physical-results.md)

See the [design provenance and evolution record](docs/provenance.md) for upstream credits, design influences and verified changes.

Tiny Tapeout IHP CMOS5L prototype for the Jane Street ASIC competition. The 16-byte programmable engine can transmit UART frames and wait for a synchronized input with a deadline. It captures an 8-bit run timestamp on match or timeout.

The routed halt-or-retry prototype fits **8×4 tiles at 50 MHz** and passes Tiny Tapeout precheck and gate-level simulation. One clock-buffer fanout violation remains open. [Verification report](docs/physical-results.md) · [Download the verified layout](https://github.com/rohen97/protocol-emulator-asic/releases/tag/prototype-8x4-cb3bf22)

The [AS5040 handshake benchmark](bench/as5040/README.md) compares a three-byte ASIC program with a 20-byte RP2040 PIO program at the same clock rate. It also compares retry programs under three consecutive timeouts followed by a valid reply. Both engines recovered from one host start in simulation.

Run the RTL regression from this directory with Icarus Verilog:

    iverilog -g2012 -s smoke -o smoke.vvp src/project.v test/smoke.v
    vvp smoke.vvp

The regression covers two UART frames, an early match, a deadline match, and timeout.
