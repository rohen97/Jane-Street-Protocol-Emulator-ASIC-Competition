# How I checked V5.2

I ran this release locally because GitHub Actions declined to start the [RTL](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50759153363), [standard](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50759169808), [extended](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50759178197) and [routed comparison](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50759161683) jobs for an account billing or spending limit. The red runs contain no test results. I use them here to distinguish the local checks from hosted CI.

## What I reused

I compared `src` and `info.yaml` with [the V5 build](../../docs/verification/d317613/README.md). They are identical. I checked the saved submission archive and build logs with [verify_layout.py](../v5/verify_layout.py) and the three matching Liberty libraries. The RTL, layout settings, timing corners, asynchronous paths and cell reports matched. The [ten clean prechecks](../../docs/verification/d317613/precheck.md) belong to that build. I did not generate a new layout for a firmware change.

## What I ran locally

- The legacy proof, pin properties, README demonstrations, deadline and rollover checks, I²C stretch sweep, earlier recovery and PIO comparisons and cocotb tests passed.
- V5.2 passed 296 live RTL sessions and eight functional routed sessions. These include a 40 ns selection with no clock, a 100 µs pause and a valid next read. I checked both a late cut and a late commanded fault after eight complete reads.
- All 144,180 matched V5.2 RTL cases passed, including 180 controls. I used the earlier harness's second slot, labelled v5 in the raw files, to run the V5.2 image.
- The [new challenge](README.md) passed twice in RTL. I compared the six exported CSVs and the generated viewer byte for byte. I checked all 10,000 viewer positions in a browser and exercised the log controls, the two stream summaries and the four comparison settings.
- Additional routed comparisons and older suites are running. I will record the final checks separately.

I used Icarus 13 with the [same UDP and cell models as the workflow](../../.github/workflows/v2-gates.yaml) for the routed sessions. A preliminary attempt with Icarus 12 emitted unsupported timing warnings and unknown outputs. I replaced it with the pinned Tiny Tapeout version. I also increased a simulator timeout after one local job exceeded 450 seconds. I kept the test expectations unchanged.

## How I check routed logic in batches

The conventional gate replay was slow on my laptop. I compared the first 2,300 V5 control rows against the conventional Verilator routed run before switching to a packed comparison. The independent gate suites continue to use Icarus.

1. I generated the functional cell definitions from the verified IHP library with [the existing reader](../v5/models.py). I used Yosys to flatten the routed netlist and expose the Boolean equations.
2. [My translator](logic.py) checks for the expected 3,317 single-bit registers and the actual clock and asynchronous clear connections. It rejects unknown logic. Each bit of a 64-bit integer can represent a different independent case.
3. [The checker](packed.cpp) captures the host bytes, input pins and transitions from the existing grid. It compares output enable and, while enabled, the reply bit after every chip clock and bus change. Separate rows keep a deselection between clock edges visible. I use this comparison to check the pin behaviour on which the RTL scores depend.
4. I use [one lane](mapped.hpp) for a continuous stream, with the outputs coming from the mapped equations. I never split the 10,000-request history between lanes.

This is a functional model with binary values and no propagation delays. It cannot establish analogue pulse capture, metastability performance or pad timing. My [earlier physical checks](../../docs/verification/d317613/README.md#why-i-still-need-a-board) have the same limitations for arbitrary external phase.

To repeat the cross-check I use an absolute scratch path without spaces. I first run the [RTL steps](README.md#reproduce-it), then use the unmodified V5 routed Verilog as NET and the matching typical 1.20 V, 25 °C Liberty file as LIB.

```sh
sh bench/v52/audit.sh "$work/rtl" "$work/audit" "$NET" "$LIB"
```
