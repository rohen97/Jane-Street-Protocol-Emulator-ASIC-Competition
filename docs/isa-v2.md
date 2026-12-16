# How I program the two pin engines

[Write-up](../README.md) · [Assembler](../tools/assemble_v2.py) · [Hardware](../src/project.v) · [Byte mode](info.md)

I put the time-critical decisions next to the wires. The host chooses two programs, loads them and starts them together. Each engine can then wait for a level, sample bits, drive pins or signal the other. After the exchange I can stop the pair and inspect the events in time order. Each program runs on the same chip clock.

## Try a sensor and trigger

From the repository root, print the 24-bit instructions, then the byte stream I would apply to `ui_in`, one byte per rising clock edge.

```sh
python3 -B tools/assemble_v2.py examples/v2/responder.asm
python3 -B tools/assemble_v2.py --host examples/v2/responder.asm examples/v2/trigger.asm
python3 -B test/v2_assembler.py
python3 -B test/v2_reactive.py
```

The first [source](../examples/v2/responder.asm) is a 24-word SPI sensor. The [other](../examples/v2/trigger.asm) is a seven-word trigger. The assembler test compares every word against an independent [Python generator](../tools/v2_reactive.py). The pin test loads those same words and checks seven live exchanges. See [how I aligned the trigger](reactive.md).

For a small one-lane example, assemble [a probe with four attempts](../examples/v2/probe.asm) with `--host` and omit the second file. The host stream clears both banks, so B will stay off. Each bank holds up to 32 words. Numbers accept decimal and `0x` or `0b` prefixes. Labels point to word addresses within one bank. A `#` starts a comment. The assembler rejects invalid widths, unresolved targets and overlong images. Protocol correctness and safe wiring are still my responsibility.

## Guarded SPI extension

In the [edge-driven example](../bench/recovery/guard.md) I use three words introduced after layout 174e84d. Do not load them into that layout.

| Instruction | Encoding | Behaviour |
|---|---|---|
| `GUARD` | `E40000` | Release all pins and clear open-drain mode. Reserve pin 0 as input. A high pin 0 directly disables pin 3. A synchronized high during `WAIT 3 0` or `WAIT 3 2` with any duration stops the lane with tag FE. |
| `FRAMES n` | `700100` OR n | Set a second 8-bit loop counter, 1 to 255. |
| `ADVANCE target` | `800100` OR target | Like NEXT on the second counter. |

Start clears guard and both counters. DRAIN disables guard. Ordinary programs keep their original behaviour. Keep select high long enough to be sampled and release completed outputs before selecting again. A raw glitch can temporarily disable drive.

## Pins and clock

| Signal | In dual mode |
|---|---|
| `clk`, `rst_n`, `ena` | Single clock, active-low reset, Tiny Tapeout project enable |
| `ui_in[7:0]` | Host command or read selector |
| `uo_out[7:0]` | Host result, normally `0xA0 + 2 × busy_B + busy_A` |
| `uio[3:0]` | Engine A, local pins 0–3 |
| `uio[7:4]` | Engine B, local pins 0–3 mapped to physical 4–7 |
| `uio_oe` | One enable per wire. A zero releases the wire. |

At 50 MHz a clock takes 20 ns. The SENT capture example deliberately runs the whole chip more slowly. Each UIO input passes through two registers. Host commands on UI are synchronous. An instruction testing a pin at tick `t` sees the digital value sampled at `t − 2`. This is a level test. Wait for the opposite level first when an edge matters. Leave sufficient settling time, including before the first test. Hardware near a sampling edge needs separate characterization.

**Wiring matters.** No physical pin is added or internally shorted to another. For loopback I connect compatible pins in the fixture. For independent protocols I leave the groups separate. I use pull-ups on open-drain lines. Each program starts in push-pull mode with every output released. Set `DRAIN` before the first bus drive. Never join two independently driven push-pull outputs. See [paired wiring](paired.md#how-i-connected-the-pins) and [I²C wiring](i2c.md).

## Host operations

I start with enable high, assert reset low across a clock edge and deassert it while the clock is low. That selects the original byte engine. Enter dual mode while it is stopped. Keep host inputs stable around the rising edge. Supply each command for one edge, then change it. In particular a held start could start another run when the engines finish.

| UI byte, hexadecimal | Action |
|---|---|
| `4E` | Enter dual mode from idle byte mode. |
| `40`, `41` | Select A or B and clear its loaded length and loader error. Both engines must be idle. |
| `50`…`5F` | Append the low nibble while loading. Six nibbles form one 24-bit word, most significant first. |
| `C6` | Read blocked-bank bits 0 and 1 for A and B. A partial word, extra word or nibble outside a load blocks start. Clear and reload the affected bank. |
| `4A`, then `00` | Start both if idle and neither bank is blocked. Empty banks stay idle. Execution begins on the next edge at tick zero. |
| `00` | Keep running, read busy bits. No host service required. |
| `4B` | Abort both at this edge, release outputs and retain logs. |
| `80`…`8F`, `A0`…`AF` | Select a record on A or B, respectively. Latch the selection on a rising edge. |
| `C0`…`C4` | Read payload low, payload high, tag, tick low, tick high on UO. Out-of-range records read as zero. |
| `C5` | Read selected bank flags. Bits 4–0 count records, bit 5 is zero, bit 6 indicates terminal timeout, bit 7 overflow. |
| `4F` | Leave dual mode. Reset and deselection also return to byte mode. Reload the two banks on next entry. |

Read selectors drive a combinational result. I read after halt or abort, before another start clears the records and flags. A restart reuses complete programs. The loader counts words. It cannot detect a lost *whole* word without an independently supplied expected length. The host needs to check the transfer. The longest two-bank host stream takes 389 clocks including the final idle byte.

## Instructions

Each word uses its top four bits for the opcode. Each engine has a program counter, one 16-bit transmit register, one 16-bit receive register, a loop counter and a run-wide retry counter. Ordinary instructions take one clock. A duration includes its first clock and encodes the requested count minus one. Falling past the last word executes a stop. For a 32-word bank that includes falling past address 31.

`mask` and `levels` are four-bit numbers. The low bit refers to local pin zero. For outputs, a mask bit of one requests drive. For waits, a one selects a pin to compare. Ordinary pin changes replace all four directions and levels. Other operations leave them alone unless noted.

| Hex | Assembly | Effect |
|---|---|---|
| 0 | `STOP` | Stop this engine and release all pins. |
| 1 | `DRIVE mask levels clocks` | Set pins for 1–4,096 clocks. |
| 2 | `WAIT mask levels clocks` | Wait up to 4,096 samples for all selected levels. A timeout stops and releases. |
| 3 | `RETRY mask levels clocks` | Same match. On a miss restart at address zero if budget remains. |
| 4 | `LOAD word` | Replace the 16-bit transmit register. |
| 5 | `OUT mask levels pin clocks` | Replace the selected pin level with the transmit MSB. Shift left once on the final clock. Duration 1–1,024. |
| 6 | `IN mask levels pin clocks` | Drive the requested levels. Shift the sampled bit into the low end of RX on the final clock. Duration 1–1,024. |
| 7 | `COUNT n` | Set the loop count to 1–255. |
| 8 | `NEXT target` | If the count exceeds one, decrement it and jump. Otherwise continue. |
| 9 | `MARK tag` | Append the current tick, eight-bit tag and RX value. |
| A | `CAPTURE pin` | Shift a sampled bit into RX without changing the outputs. |
| B | `BEQ mode value target`, `BNE mode value target`, `JUMP target` | Compare against the low byte of RX, or jump unconditionally. |
| C | `SIGNAL` | Send one notification to the other running engine. |
| D | `AWAIT clocks` | Consume a pending notification or wait 1–1,048,576 clocks. A timeout stops the lane. |
| E | `DRAIN mask` | Choose open-drain pins and release all four outputs. A requested high thereafter releases a selected wire. |
| E | `LIMIT attempts` | Set 1–64 attempts including the first, default 64. Re-execution preserves accumulated misses. |
| F | `UPDATE mask levels keep clocks` | Preserve both level and direction for each one in `keep`. Set all other pins for 1–256 clocks. |

### Encoding details

The opcode occupies bits 23–20. Unused bits are zero in assembled images.

| Operation | Remaining fields, inclusive bit positions |
|---|---|
| DRIVE, WAIT, RETRY | mask 19–16, levels 15–12, duration minus one 11–0 |
| LOAD | word 15–0 |
| IN, OUT | mask 19–16, levels 15–12, local pin 11–10, duration minus one 9–0 |
| COUNT, NEXT, MARK, CAPTURE | count 7–0, target 4–0, tag 7–0 or pin 11–10 respectively |
| BEQ, BNE, JUMP | invert 19, mode 18–16, compare value 12–5, target 4–0 |
| AWAIT | duration minus one 19–0 |
| DRAIN, LIMIT | bit 19 clear for drain mask 3–0, set for attempts minus one 5–0 |
| UPDATE | mask 19–16, levels 15–12, keep 11–8, duration minus one 7–0 |

Comparison codes are `byte` (0), `bit0` (1), `address` (2, bits 7–1), `bit7` (3), unconditional jump (4) and `bits01` (5). Modes 6 and 7 are reserved. Both operands use the same bit positions. To test seven-bit I²C address `0x52` use `BEQ address 0xA4 match`. The last bit can then select read or write.

## Deadlines and records

- The last allowed sample counts. A matching wait continues without a record. Put `MARK` next to record the following clock. A timeout itself appends tag `FF` on retry or `FE` on terminal failure. I keep those tags reserved in my programs.
- A retry jumps to word zero and retains the current outputs, receive history and other registers. The entry program must establish its own idle levels, delays, loop counts and transmit data. The limit bounds retry misses. Explicit program loops can still run indefinitely.
- Each peer has one pending bit. A notification becomes usable on the following clock. Additional unconsumed notifications merge. A new one arriving during consumption remains pending. A signal delivered on the expiry edge is too late if no earlier signal is pending.
- The shared timestamp wraps at 65,536 clocks, or 1.31072 ms at 50 MHz. Each lane retains the first 16 events. A seventeenth sets overflow without replacing earlier records. An overflow can hide a terminal event, so check both flags. This is a finite trace, with no streaming or host backpressure.
- Each [record](../tools/assemble_v2.py) holds 16 receive bits, an eight-bit program tag and a 16-bit timestamp. If I rule out counter wrap between events, equal timestamps mean the observations occurred on the same chip clock. They do not establish a finer ordering.
