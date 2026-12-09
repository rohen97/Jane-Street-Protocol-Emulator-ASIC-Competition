# Physical verification of the protocol emulator

## First routed prototype

Tiny Tapeout routed the 16-byte program engine on IHP SG13CMOS5L with LibreLane 3.1.0rc1. At revision `dd60524`, the 8×4 layout passed physical precheck and static timing at 50 MHz. Gate-level simulation exposed a startup failure. [Build, reports and failing waveform](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48220818493)

| Measurement | Result |
|---|---:|
| LEF width × height | 1,724.160 × 710.640 µm |
| Standard-cell area | 20,874.7 µm² |
| Reported instance utilization | 1.728% |
| Detailed-route DRC errors / LVS errors / antenna violations | 0 / 0 / 0 |
| Tiny Tapeout precheck | All 10 reported checks passed |
| Maximum fanout violations | One clock-tree driver at each corner. The fast-corner report lists 16 loads on `clkbuf_0_clk/X` against a limit of 8. |

### Extracted timing at a 20 ns clock period

| Nominal interconnect corner | Worst setup slack (ns) | Worst hold slack (ns) |
|---|---:|---:|
| Fast, 1.32 V, −40 °C | +11.407 | +0.148 |
| Typical, 1.20 V, 25 °C | +11.223 | +0.349 |
| Slow, 1.08 V, 125 °C | +10.926 | +0.705 |

Setup and hold violation counts and total negative slack were zero. The maximum slew and load capacitance checks also reported zero violations. The utilization figure excludes filler cells. The host loader and the two-stage trigger synchronizer have different input timing assumptions. The digital simulation tests clock-sampled trigger arrival, and does not measure analog metastability or silicon performance.

### Failure and reproduction

The RTL regression passed. On the routed netlist, the duration counter read `0xx0x0` after reset in the first UART test. Unknown bits propagated to the program counter and then to TX at 185 ns. A local replay using the submitted netlist, the PDK revision recorded in `tt_submission/pdk.json` and Tiny Tapeout's Icarus 13.0 reproduced the failure. Eight reset clocks also reproduced it. Both original gate-level tests failed. The separate viewer job received a GitHub Pages 404 while deploying the viewer.

Revision `4d55f9b` clears the duration counter on idle clocks, including the start edge, and increments it only while an instruction continues. The reset still acts on the rising clock edge. The cocotb test clock now matches the 20 ns physical constraint. [Change](https://github.com/rohen97/protocol-emulator-asic/commit/4d55f9b8f8e23f3a8d5fab54d71fc72c3e6b3223) · [New physical build](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48235697388)

### RTL diagnostics

The tests exercise two UART bytes at different bit periods, early and last-sample matches, timeout, timestamp readback and reset during a 64-cycle drive followed by replay. A separate sweep covers every 6-bit deadline encoding and each trigger position through one cycle past the deadline. Its independent cycle-count calculation includes the two synchronizer stages. All 1,953 match and 191 timeout cases passed on the revised RTL. [Diagnostic source](../test/deadline_sweep.v) · [RTL test run](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48235697359)

A second image reaches all 16 addresses. It attempts to overwrite its final HALT during execution, crosses the 8-bit counter rollover, and matches on the final allowed sample at cycle 268. It returned timestamp 12 and halted at address 15. [Test source](../test/timestamp_wrap.v) · [RTL test run](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48236190216)

A two-state Yosys proof compared the RTL before and after the counter change. Starting with identical arbitrary program memory, one reset edge establishes equal observable state. An induction step proves every subsequent common input preserves that equality. Both checks passed with Yosys 0.52. The model allows the private counter to differ while idle. Four-state startup in the physical netlist is checked separately by gate-level simulation. Reproduce the proof from a checkout with history using `python test/prove_counter_change.py`. [Proof](../test/prove_counter_change.py)

## Second routed prototype

At revision `4d55f9b`, the duration counter cleared to `000000` on reset, but the four-bit program counter read `00x0` and TX became unknown on the first drive instruction. Both official gate-level tests failed. A local Icarus 13.0 replay of the submitted gate netlist reproduced the UART failure. The two-state equivalence proof above and the four-state gate test answer different questions. [Second build](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48235697388)

This layout fit the same footprint, used 21,023.5 µm² of standard cells and reported 1.740% utilization. At 50 MHz its minimum setup slack was +10.920 ns and minimum hold slack was +0.147 ns. Detailed routing and LVS reported zero errors. The clock root still drove 16 loads against the fanout limit of 8.

Revision `6e6e6f8` gives all control registers a dedicated asynchronous reset and keeps the program store clocked and writable only while halted. Its reset regression checks that TX returns high before another clock edge and then replays the loaded image. The local technology-mapped smoke test, deadline sweep and rollover diagnostic passed before routing. [Reset change](https://github.com/rohen97/protocol-emulator-asic/commit/6e6e6f8684b0ed6e4826fdde2a66bd7724bb7d06) · [RTL run](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48241314925) · [Physical build](https://github.com/rohen97/protocol-emulator-asic/actions/runs/48241314828)
