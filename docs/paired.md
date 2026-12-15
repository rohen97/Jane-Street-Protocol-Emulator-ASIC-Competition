# What if the sensor answers on time with the wrong value?

[Competition write-up](../README.md) · [Programs](../tools/v2_programs.py) · [Pin and event records](verification/v2/paired.txt)

My first chip could tell me whether a sensor answered. A broken sensor can pass that test. I wanted to reproduce two exchanges with identical response times, change just one bit and see whether I could tell them apart.

I loaded one program to request an angle and another to imitate an encoder. I connected their pins in the simulator, started both together and left the host idle. In each run the encoder ignored three requests. On the fourth it signalled presence after **80 ns**. The controller logged the 16-bit word **32.72 µs** after selection and the host inspected it after both programs stopped.

![Three unanswered selections, then two fourth-reply waveforms. The only changed bit is parity.](figures/v2-fourth.png)

Both words encode angle 341 in the top ten bits. The next five bits report sensor status. The last bit makes the total number of ones even. The host accepted `0x5560` and rejected `0x5561` because it had odd parity. This check catches a single flipped bit. Two flipped bits can escape it.

## Follow the fourth request

I based the format on the [AS5040 encoder, pages 14 and 18–20](https://www.mouser.com/datasheet/2/588/AS5040_DS000374_4_00-2066720.pdf#page=18). The controller uses a 50 MHz engine clock. Each tick lasts 20 ns. In [cases 1 and 3](verification/v2/paired.txt), tick zero is the first execution cycle.

| What I measured | Tick | Time from start |
|---|---:|---:|
| Controller pulls select low | 30, 69, 108 | 0.60, 1.38, 2.16 µs |
| Controller records a timeout and retries | 38, 77, 116 | 0.76, 1.54, 2.32 µs |
| Fourth selection starts | 147 | 2.94 µs |
| Encoder drives data high | 151 | 3.02 µs |
| Controller records presence | 155 | 3.10 µs |
| First falling edge of the 500 kHz clock | 182 | 3.64 µs |
| Controller raises select after 16 bits | 1,782 | 35.64 µs |
| Controller records the word | 1,783 | 35.66 µs |
| Encoder records completion | 1,787 | 35.74 µs |

The controller sees the wire through two input registers. The wait tests that synchronized value, then `MARK` logs the following clock. That explains why the data rises at 151 and the presence record says 155. The top of the figure shows the request timing. The lower panel uses a different time scale to show all 16 bits.

In the trace, `P 151 83 aa` means tick 151, output-enable mask `0x83` and sampled pins `0xAA`. I record changes only. `S 0 05` means lane A has five records with no fault or overflow. `E 0 1783 02 5560` means lane A logged tag `0x02` and data `0x5560` at tick 1,783. The tags are `FF` for retry, `FE` for terminal timeout and, in this program, `01` for presence, `02` for the word and `03` for target completion.

The retry limit and log depth are separate. Lane A needs two spare records for presence and data. After 14 misses it can still retain both. With 15 misses the word would be lost and the log would flag overflow. I check that flag before trusting the trace.

## How I connected the pins

The [test fixture](../test/v2_paired.v) models external wires. The chip has two groups of four pins. The paired examples join corresponding pins outside the chip. There is no internal loopback.

| Lane A | Lane B | Encoder | Full-duplex SPI | Idle bias in fixture |
|---|---|---|---|---|
| UIO0 | UIO4 | Select | Select | High |
| UIO1 | UIO5 | Clock | Clock | High |
| UIO2 | UIO6 | Unused | Controller to target (MOSI) | Low |
| UIO3 | UIO7 | Encoder data | Target to controller (MISO) | Low |

The pull-down on encoder data gives silence a definite low level. An open-drain output can drive low or release the line. It needs an external pull-up to produce a high. The simulator applies ideal bias instantly. A board would need compatible voltage levels, a shared ground, appropriate pull resistors and measurements of rise and release times. I would disconnect the links before running independent programs that could drive the same wire.

## How I challenged the model

Two programs sharing a clock could agree on the same timing mistake. I added an independent SPI controller with a 492 ns half-period, so its edges move relative to the 20 ns engine clock. I also checked who drove every connected wire each tick. A correct logic level alone could hide two outputs driving it together.

| Cases | What I checked |
|---:|---|
| 16 | Eight encoder words, each returned on request one and request four. I checked parity, startup, overflow, linearity and magnetic field flags in host software. |
| 32 | Four SPI modes × four byte pairs × both role assignments at 1 MHz. I checked both directions at the expected sampling edge and one tick either side. |
| 12 | The independent controller drove UIO0–2, sent `0x96` and sampled `0xB2` on UIO3. I varied the starting offset by 1, 9 and 17 ns in every mode. Lane B was idle. |
| 4 | With no links between lanes, A sent SPI data while B transmitted UART byte `0xA6` on UIO4 at about 115,207 baud. The SPI return line stayed low. |
| 4 | All four wires changed owner twice with two undriven clocks per handover. Separate cases checked open-drain release, a last-sample match against a shorter timeout, and preservation of the first 16 records on overflow. |

I also checked abort, deselection and reset at the end of every batch. These **68 cases** check specific programs in digital simulation. The encoder uses a scripted delay and predefined words. The SPI targets here return preloaded bytes. I have not measured pad delays, electrical noise or behavior near a physical sampling edge.

## Why I needed room for nine timestamps

In [my first SENT receiver](sent.md), the host had 1.28 µs to read each timestamp. A missed read could ruin an entire message. I counted the falling edges needed for one frame. Sync, status, five data digits and a checksum give eight intervals. Measuring eight intervals takes **nine edges**, including the start of the next frame. Eight entries would lose the last interval. A 16-entry log holds the frame, though two continuous frames would need 17 edges.

I connected the independent sender directly to UIO0. The [six-word receiver](../test/v2_buffered.v) waits for low, marks the time and waits for high before looking for another falling edge. This removes the old inverter and the need to read during the frame. I kept the 640 ns receiver clock and replayed [the original inputs](verification/e951ff3/sent_clock.csv).

Here is the first measured frame, with a 3.2 µs sender tick and 5 ns starting offset. All entries are receiver clocks.

| Reading | Sync | Status | D1 | D2 | D3 | D4 | D5 | CRC | Next sync |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V1, 8-bit stamp | 2 | 26 | 86 | 151 | 221 | 40 | 120 | 205 | 64 |
| V2, 16-bit mark | 3 | 283 | 343 | 408 | 478 | 553 | 633 | 718 | 833 |
| Gap to next mark | 280 | 60 | 65 | 70 | 75 | 80 | 85 | 115 | |

Sync is 56 sender ticks, so 280 ÷ 56 gives five receiver clocks per tick. The first data gap is 408 − 343 = 65 clocks, or 13 sender ticks. Subtracting the fixed 12 gives digit 1. The frame decodes to status 0, payload `0x12345` and checksum `B`.

I predicted all nine marks from the sender's schedule before decoding each frame. Subtracting the extra `MARK` clock and keeping the low byte also reproduced every V1 stamp. **All 1,088 frames and 9,792 marks passed** across 17 tick lengths, four starting phases and 16 payloads. The host still aligns each frame, reads the records after halt and checks the checksum. The test assumes a stable sender tick within each frame.

## Reproduce the checks

I used Python 3.10+ and Icarus Verilog from the repository root. Only the figure needs Matplotlib.

```sh
python3 -B test/v2_paired.py --jobs 4
python3 -B test/v2_buffered.py
python3 -B tools/plot_v2.py
```

The [paired checker](../test/v2_paired.py) verifies the expected behavior and compares every recorded line with the archive. To inspect a fresh run separately, add `--trace /tmp/paired.txt`. For functional gate simulation, append the cell model files and netlist to either test command. Adding `--subset` to the [SENT checker](../test/v2_buffered.py) selects 12 frames at three tick lengths and all four phases.

I repeated the 68 cases and the 12-frame subset on the synthesized cell model. The pin traces and event records matched, and all 108 SENT timestamps passed. This check uses functional gates without annotated routing delay. I subsequently replayed [all 68 paired cases](verification/174e84d/pin-tests.txt) and [all 1,088 frames](https://github.com/rohen97/Jane-Street-Protocol-Emulator-ASIC-Competition/actions/runs/49626883113) on the revised routed gate model. The full replay checked 9,792 timestamps.
