# How I checked V5.2

I froze [V5.2 at commit 31d6cbe](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/tree/v5.2-frozen-31d6cbe) after all four GitHub Actions runs passed. All 22 applicable jobs passed. Three older V4 experiments run only on their own branch.

| What I checked | Result | GitHub Actions |
|---|---|---|
| RTL and continuous operation | 296 live sessions and two 10,000-request runs passed. Both event histories and the demo matched my saved copies. | [2 jobs passed](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50844006154) |
| Routed pins | All eight V5.2 live sessions passed, including recovery after a selection with no clock. | [14 jobs passed](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50844022185) |
| Extended tests | The SENT replay captured 9,792 timestamps across 1,088 complete frames. | [5 jobs passed](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50844031334) |
| Recovery on the routed circuit | All 48,000 original cases, 96,000 stress cases and 180 controls passed. | [1 job passed](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/50844013219) |

I compared the four recovery results and pin-trace files from both the RTL and routed runs with my saved files. Every byte matched. I reused the verified V5 layout because the hardware stayed the same. These are simulations. I still need to check the timing on silicon.

## What I reused

I compared `src` and `info.yaml` with [the V5 build](../../docs/verification/d317613/README.md). They are identical. I checked the saved submission archive and build logs with [verify_layout.py](../v5/verify_layout.py) and the three matching Liberty libraries. The RTL, layout settings, timing corners, asynchronous paths and cell reports matched. The [ten clean prechecks](../../docs/verification/d317613/precheck.md) belong to that build. I did not generate a new layout for a firmware change.

## What I ran locally

- The legacy proof, pin properties, README demonstrations, deadline and rollover checks, I²C stretch sweep, earlier recovery and PIO comparisons and cocotb tests passed.
- V5.2 passed 296 live RTL sessions and eight functional routed sessions. These include a 40 ns selection with no clock, a 100 µs pause and a valid next read. I checked both a late cut and a late commanded fault after eight complete reads.
- All 144,180 matched V5.2 RTL cases passed, including 180 controls. I used the earlier harness's second slot, labelled v5 in the raw files, to run the V5.2 image.
- The [new challenge](README.md) passed twice in RTL. I compared the six exported CSVs and the generated viewer byte for byte. I checked all 10,000 viewer positions in a browser and exercised the log controls, the two stream summaries and the four comparison settings.
- I compared all 144,180 V5.2 RTL runs with the routed equations using the packed check below. No reply-enable or driven-data mismatch was observed. The four exported result and trace files matched. I also ran V5 as a control.
- I ran both 10,000-attempt streams, the 6,210 timing pairs and the PS/2 tests on the mapped equations. Both stream tables, both event histories, the boundary table and the PS/2 classifications matched the RTL exports byte for byte. I compared the ten uncompressed datasets in the archive with these local runs.
- All 16 suites in my Icarus VPI replay passed, including the 1,088-frame SENT replay (9,792 timestamps), two stress seeds, the V5 pulse and edge tests, protocol examples and the previous and current live sessions. I used the same programs and assertions as the standard and extended routed jobs. Repeated suites shared by the two jobs are counted once.

[Local console excerpts](results/checks.txt) · [Raw records](results) · [SHA-256 of the uncompressed CSVs](results/SHA256SUMS)

I also ran four V5.1 and eight V5.2 live sessions, paired transfers, command responses and controller recovery directly with the IHP models. For the remaining long diagnostics I switched to the compiled equations below. I stopped the redundant direct-model batch before all its tests finished. I do not count the two methods as two independent silicon results.

I used Icarus 13 with the [same UDP and cell models as the workflow](../../.github/workflows/v2-gates.yaml) for the routed sessions. A preliminary attempt with Icarus 12 emitted unsupported timing warnings and unknown outputs. I replaced it with the pinned Tiny Tapeout version. I also increased a simulator timeout after one local job exceeded 450 seconds. I kept the test expectations unchanged.

## How I check routed logic in batches

The conventional gate replay was slow on my laptop. I compared the first 2,300 V5 control rows against the conventional Verilator routed run before switching to a packed comparison. The other diagnostic suites use Icarus with either the IHP models or an adapter to the mapped equations.

1. I generated the functional cell definitions from the verified IHP library with [the existing reader](../v5/models.py). I used Yosys to flatten the routed netlist and expose the Boolean equations.
2. [My translator](logic.py) checks for the expected 3,317 single-bit registers and the actual clock and asynchronous clear connections. It rejects unknown logic. Each bit of a 64-bit integer can represent a different independent case.
3. [The checker](packed.cpp) captures the host bytes, input pins and transitions from the existing grid. It compares output enable and, while enabled, the reply bit after every chip clock and bus change. Separate rows keep a deselection between clock edges visible. I use this comparison to check the pin behaviour on which the RTL scores depend.
4. I use [one lane](mapped.hpp) for a continuous stream, with the outputs coming from the mapped equations. I never split the 10,000-request history between lanes.

For the extended checks I compiled those same equations as an [Icarus VPI module](vpi.cpp). [The adapter](adapter.v) feeds clock, enable, reset, host and peripheral pins into the model and returns all 24 output and direction bits to the existing Verilog test benches. I use a single DUT per simulation. The VPI version also handles a changing enable pin. I checked the same eight new live cases with both the IHP models and this adapter.

This is a functional model with binary values and no propagation delays. It cannot establish analogue pulse capture, metastability performance or pad timing. My [earlier physical checks](../../docs/verification/d317613/README.md#why-i-still-need-a-board) have the same limitations for arbitrary external phase.

To repeat the cross-check I use an absolute scratch path without spaces. I first run the [RTL steps](README.md#reproduce-it), then use the unmodified V5 routed Verilog as NET and the matching typical 1.20 V, 25 °C Liberty file as LIB.

```sh
sh bench/v52/audit.sh "$work/rtl" "$work/audit" "$NET" "$LIB"
bash bench/v52/extended.sh "$work/audit" /usr/include/iverilog
for group in original stress; do
  for kind in cases pins; do
    cmp "$work/rtl/v52/$group/$kind.csv" "$work/audit/v52/$group/$kind.csv"
  done
done
```
