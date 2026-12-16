# What if the clock stops while I am talking?

[Write-up](../../README.md) · [Controller waveforms](../../test/v2_guard.py) · [Pin checks](../../test/v2_guard.v) · [PIO source](clocked.pio) · [Measured comparison](guard.csv)

A controller can pause to service another device. My old test sensor would keep transmitting on its own schedule. Worse, if the controller abandoned a read and selected a second sensor, both devices could drive the same return wire. A correct reply in a clean test told me nothing about either problem.

I separated two decisions. **When should the next bit change?** The serial clock tells me. **Who owns the wire?** Chip select tells me, even when the clock is silent.

## What changed

I had used my only loop counter to decide which request to corrupt. That forced me to spell out each bit and assume its duration. I added a second counter per engine. Now `FRAMES` counts requests, `COUNT` counts bits and `ADVANCE` chooses the fault path. I wait for eight command clocks, shift out 15 data bits, then send the correct or inverted parity bit. The command value is ignored in this fixed-format test. My separate [command decoder](../../docs/reactive.md) still handles byte-dependent replies.

The other change takes place outside the instruction loop. `GUARD` reserves local pin 0 as active-low select. When select rises it blocks the output enable of pin 3 directly, leaving the wire undriven. Only the permission to drive uses the unsynchronized pin. The program still sees inputs through two registers. A guarded clock wait that sees deselection stops with tag `FE`, even if no more clocks arrive. After an interrupted transfer I check the error and restart the pair. Ordinary complete transfers and retries continue autonomously.

## The same external waveforms on two machines

I used a 50 MHz system clock and an independent mode-0 controller model. Every command is `0x25`. Both responders saw the same sequence of edges. I checked every returned bit against `0x5560` or `0x5561`, measured the four-tick pulse and read back the ASIC event records. These are precomputed traces with a scheduled retry. The [earlier experiment](README.md) separately exercises the decision to retry based on parity.

| Test | ASIC | RP2040 PIO emulator |
|---|---|---|
| 500 kHz, 1 MHz, 2 MHz | All bits correct | All bits correct |
| Changing high and low times, including a 10 µs extra pause | Two faults and two clean retries | Same |
| Fault launch after final falling data edge | 8 ticks (160 ns) | 5 ticks (100 ns) |
| Release on ordinary deselection | Before next system edge | 3 ticks (60 ns) |
| Deselect with clock stopped during data | Released in all 32 cuts | Still driving at end of 26-tick observation |
| Responder program | 24 × 24 bits | 25 × 16 bits |

The independent ASIC witness adds 10 instructions. This PIO comparison measures the responder and trigger only. I used one PIO state machine with two ticks of input synchronization and no external output gate. Its wait for the clock can stall while select changes. This is a limit of [this program](clocked.pio). I would also consider separate gating hardware on a board.

The controller completed **116 frames**, including a fault on request 100 and a valid reply on 101. I also interrupted each of the 15 data bits at both clock levels and repeated two cuts with a different bit period. In total I checked 2,104 sampled bits per implementation. The ASIC test requires an active driver just before deselection, checks release between system edges, then checks for reassertion throughout deselection.

PIO launches the error sooner. At 1 MHz both send it before the same sampling edge. My reason to change the chip was to give up the bus even if that sampling edge never arrives.

I reran the [same 36 cases on the routed netlist](../../docs/verification/6fd4062/guard.txt). All passed. [Gate run](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49734910377/job/153209570171) · [Layout](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/releases/tag/prototype-8x4-6fd4062)

## Limits I would put on the bench

- Zero additional clock edges means a combinational path. Physical cells, routing and pads take time to switch. The test samples one simulation nanosecond after select rises in a functional model. That is **not** a one-nanosecond silicon specification.
- I tested a 12-tick low and 13-tick high at 2 MHz. In the mixed trace I varied each half-cycle. The synchronized program needs setup margin, and a single pin wait expires after 4,096 samples. The trigger waits up to 1,048,576 ticks. Arbitrary speeds and indefinite stalls are outside this result.
- I kept select high for 26 system clocks between transactions. Do not assume a glitch or a short pulse resets the program. The direct gate follows the actual select level. An interrupted frame needs explicit recovery before reuse.
- Use the guarded program only with the matching RTL. The earlier layout does not implement the gate or the second counter.

## Reproduce

From the repository root with Icarus Verilog and Python 3.11 in a virtual environment, run

```sh
python -B tools/recovery.py --every 100
python -B test/v2_guard.py
python -m pip install -r bench/as5040/requirements.txt
python -B bench/recovery/guard.py > observed.csv
diff -u bench/recovery/guard.csv observed.csv
```

[RTL tests and PIO comparison](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49723309096) · [Physical build](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49722794799)
