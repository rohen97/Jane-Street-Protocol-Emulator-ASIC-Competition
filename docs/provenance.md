# Design provenance and evolution

## Starting point

Jane Street asks entrants to demonstrate protocols that can change after fabrication. Our design question was how the same programmable engine could generate a serial waveform and report whether a peripheral responded by a specified clock cycle. [Competition brief and judging criteria](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq)

The repository descends from Tiny Tapeout's Apache-2.0 IHP Verilog template. We retained the shuttle interface, simulation infrastructure and build workflows, selected the 8×4 allocation, replaced the example logic and tests, and added a standalone RTL regression. The template is the only reviewed project from which this prototype directly incorporates code. [Upstream snapshot](https://github.com/TinyTapeout/ttihp-verilog-template/tree/3b87b05b738e62103995470f655c4d218d6407fb) · [Repository licence](../LICENSE)

## Design references

| Reference reviewed | Decision it informed |
|---|---|
| [Pico de Gallo on BoardRepo](https://boardrepo.com/opendevicepartnership/pico-de-gallo) and [upstream Python examples](https://github.com/OpenDevicePartnership/pico-de-gallo/tree/3a6654a88cc5052c2537b4433741f5a1228f7f0e/crates/pyco-de-gallo/examples) | Its UART echo and SPI loopback scripts suggested using an independent peer for later interoperability tests. Our current tests observe simulated pins. |
| [pico-ice on BoardRepo](https://boardrepo.com/tinyvision-ai-inc/pico-ice) and [SDK synthesis wrapper](https://github.com/tinyvision-ai-inc/pico-ice-sdk/blob/f3ddedcdabdbb929939720df0856f2f6b39962fc/examples/rp2_ice_i2c/rtl/top_synthesis_ice40.v) | The example uses an FPGA I/O primitive and a power-up reset counter. Our engine uses explicit reset. A future FPGA demonstration can supply its own pin wrapper. |
| [RP2040 PIO, chapter 3](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) and [Glasgow applets](https://glasgow-embedded.org/en/applets/index.html) | Baselines for timed pin programs and extensible protocol instruments. PIO is a candidate comparison for the instruction cost of waiting, timing out and recording the result. |
| [Linux I²C fault injector](https://docs.kernel.org/i2c/gpio-fault-injection.html) and [Corelis exerciser manual](https://www.corelis.com/downloads/busanalyzers/CAS-1000-I2C-E-Users-Manual-Edition-15.pdf) | Established precedents for testing recovery and observing unusual bus conditions. They motivated a reproducible deadline test. Protocol fault injection itself predates this project. |
| [Public protocol-emulator architecture](https://github.com/Rishadd/protocol_emulator/blob/main/docs/PROTOCOL_EMULATOR_ARCHITECTURE.md) | The author describes timestamping and FPGA testing, and distinguishes proposed deadline features from implemented ones. This informed our choice to demonstrate exact deadline behaviour before making comparative claims. |
| [Tiny Tapeout CMOS5L SRAM example](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example/tree/15ac9bc8560384d1ca7b24e5df0b7b82357d98db) | Reference for a larger program store. The first prototype uses 16 writable bytes implemented in registers. |
| [Foxglove](https://boardrepo.com/greatfet-hardware/foxglove), [Tiny Tapeout Audio Pmod](https://boardrepo.com/michaelbell/tt-audio-pmod), [official Pmod library](https://github.com/TinyTapeout/kicad-tinytapeout-pmod-lib/tree/9ee6345a6153ca20004fca47eec910166af836d7) and [demo-board firmware](https://github.com/TinyTapeout/tt-micropython-firmware/tree/15ba5ced7aae7746ea2f9004cb412109c9fe9c83) | Board-level references for voltage translation, connector layout and eventual bring-up. |
| [OpenRPDK28 snapshot](https://github.com/RIOSLaboratory/OpenRPDK28/tree/9e5c095030b96bbafb24ae83ae09a92e6b8578af) | Educational reference for interpreting process-specific models and layout layers. Our fabrication target is IHP CMOS5L. |

## Implementation record

| Revision | Change from baseline | Evidence and limits |
|---|---|---|
| [First prototype, ecd9460](https://github.com/rohen97/protocol-emulator-asic/commit/ecd946092c87ab784f42039d4f4c68326052e2a0) | Replaced the template example with a host-loaded program. One program generates UART frames. Another waits for a synchronized high input up to a programmed deadline, records an 8-bit run timestamp and continues on match or halts on timeout. A match on the final sample wins. | The [RTL regression](../test/smoke.v) checks two UART frames, an early match, a final-sample match and a timeout. [Generic synthesis](../synthesis.log) reported 476 cells. Routed area, silicon timing and performance relative to PIO are unmeasured. |
| [Routed prototype, 6e6e6f8](https://github.com/rohen97/protocol-emulator-asic/commit/6e6e6f8684b0ed6e4826fdde2a66bd7724bb7d06) | Gate-level startup failures in two preceding layouts led to explicit control-register reset. Program memory survives reset. | [Routed measurements and failure history](physical-results.md) record 8×4 fit, 50 MHz timing, 10 passing precheck items, the gate-level deadline sweep and the remaining clock-root fanout violation. |
| [AS5040 comparison, 9e1280e](https://github.com/rohen97/protocol-emulator-asic/commit/9e1280e) | Used the encoder datasheet to define a device-select exchange and wrote an RP2040 PIO program for the same deadline and timestamp. | [Program images, method and measurements](../bench/as5040/README.md) show the ASIC used 3 bytes and PIO used 20 bytes at 25 MHz. All ten behavioral traces agreed on the verdict and response edge. |

For each subsequent improvement, append a row with the implementation commit, the upstream reference or previous revision, the behaviour changed, and the test or measurement that demonstrates the difference. For a performance claim, record the workload, clock, tool versions and both baseline and new results. Candidate experiments include comparing a bounded response against a PIO implementation and repeating the UART tests after replacing register memory with SRAM.

Codex assisted with source review, architecture exploration, RTL, tests, documentation and running the prototype regression and synthesis.
