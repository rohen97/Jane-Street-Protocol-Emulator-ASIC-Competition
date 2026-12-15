# How I taught the routed chip a sensor protocol

[Competition write-up](../README.md) · [Program generator and host decoder](../tools/sent.py) · [Recorded pin data](verification/e951ff3/sent.csv)

I wanted a test that could fail even when every pulse arrived. I chose Single Edge Nibble Transmission (SENT), a sensor interface that tells the receiver a value by how long it waits between falling edges. This uses the same input synchronizer, timer, output and four instructions as my encoder probe. I wrote the programs after I routed [the chip](physical-results.md). [Reproduce the diagram](../tools/plot_sent.py) with Python and Matplotlib.

## Read a message by hand

My example uses a fast-channel frame with five data nibbles and no pause. A nibble holds four bits. The first gap lasts 56 ticks and gives the receiver a time reference. For each remaining gap, subtract 12 from its length in ticks. This yields the status, five digits of the reading and a four-bit cyclic redundancy check (CRC). The falling edge at the start of the next frame closes the last interval. I used [Microchip DS70005145B, pages 8 and 10](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/ReferenceManuals/70005145b.pdf#page=8).

| Measurement | Sync | Status | Data 1 | Data 2 | Data 3 | Data 4 | Data 5 | CRC | Next sync |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Captured stamp | 2 | 58 | 70 | 83 | 97 | 112 | 128 | 145 | 168 |
| Gap to next stamp | 56 | 12 | 13 | 14 | 15 | 16 | 17 | 23 | |
| Hex value | | 0 | 1 | 2 | 3 | 4 | 5 | B | |

For example, 83 − 70 gives 13 ticks, which means a first digit of 1. The two input registers add the same delay to both stamps. Subtraction removes the delay. I subtract modulo 256 so a counter rollover between edges still gives the right gap.

![SENT intervals and a one-tick error in the first digit](figures/sent.png)

## Reproduce the two roles

From the repository root with Python 3.10+ and Icarus Verilog, run

```sh
python3 -B test/sent_replay.py
python3 tools/sent.py tx 0x12345 > tx.asm
python3 tools/sent.py rx > rx.asm
python3 tools/assemble.py tx.asm tx.hex
python3 tools/assemble.py rx.asm rx.hex
python3 tools/sent.py decode 2 58 70 83 97 112 128 145 168
```

The last command prints `status=0 payload=0x12345 crc=B`.

**Transmit.** I supply a 250 kHz chip clock and start with `0x20`. Each tick lasts 4 µs. For every pulse I drive low for five ticks and high for the remainder. Eight pairs of instructions fill all 16 bytes. Wrapping from address 15 to zero repeats the reading. The host calculates the CRC before loading. Changing the reading requires reloading the program.

**Capture.** I reset the same instance, reload it through the [host pins](info.md) and start again with `0x20`. The fixture replays the recorded signal through a logical inverter into `uio_in[0]`. Each falling edge now looks like a high input. The following four instructions repeat four times in the store.

```text
WAIT_HIGH 64   # capture the synchronized input time
LOW 2          # tell the host to read a fresh stamp
HIGH 2         # let the pulse finish
HIGH 2         # return to the wait before the next pulse
```

The six clocks after a match keep a level-sensitive wait from recording a five-tick low twice. The next falling edge is at least 12 ticks away. The host uses `ui_in = 0x80` then `0x81` to read one half of the timestamp per strobe clock. A missing signal eventually halts the next wait. The [fixture](../test/sent_replay.v) uses one instance twice. It stores the trace outside the chip.

## What happens if the sender runs at a different speed?

I wrote a second receiver for a fixed 640 ns clock and independent sensor ticks between 3.2 and 4.8 µs. It uses the same hardware. The host starts in retry mode with `0x30`.

```sh
python3 tools/sent.py rx --calibrated > calibrated.asm
python3 tools/assemble.py calibrated.asm calibrated.hex
python3 -B test/sent_clock.py
python3 tools/sent.py decode --calibrated 2 96 171 252 84 178 22 128 16
```

I used three properties of the timing.

1. **One pulse produces one read.** A five-tick low lasts at most 37.5 receiver clocks. The next falling edge is at least 60 clocks away. The program waits 40 clocks after each match with `LOW 2`, `HIGH 19` and `HIGH 19`.
2. **The wait can restart.** A 56-tick sync interval is longer than a single 64-clock wait. Each timeout restarts at another wait. Only a match executes the low strobe. The host ignores intervening timeout timestamps.
3. **The frame tells me how to undo a wrap.** Sync spans 280 to 420 clocks. I subtract the first two stamps modulo 256 and add 256. Every other gap is at most 203 clocks, so modular subtraction alone suffices. For a measured gap `d` and sync length `S`, I round `56 × d / S` to the nearest tick. With a constant sender tick and ideal sampled edges, each interval has less than one clock of rounding error. I reject a candidate `n` outside 12 to 27 or with `|56d − nS| ≥ 56 + n`.

The [independent peer](../test/sent_clock.v) drives the input on its own nanosecond schedule. I used 17 tick lengths in 100 ns steps, four starting phases and 16 payload patterns at each setting. [The checker](../test/sent_clock.py) predicts every captured byte from the source edge times before running the decoder. The [measurements](verification/e951ff3/sent_clock.csv) contain the exact inputs and all nine stamps per frame. No sender speed is passed to the decoder.

## How I tried to fool it

I compared every transmitted level with a separately constructed waveform. The generator divides by the CRC polynomial bit by bit. The test uses the independent nibble recurrence in [Microchip example 4-1](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/ReferenceManuals/70005145b.pdf#page=10). Then I changed the first frame during replay and checked the next one without restarting the receiver.

| Deliberate change at the nominal rate | What the host saw |
|---|---|
| Extend the first data interval from 13 to 14 ticks | A legal digit changed from 1 to 2. The original CRC failed. |
| Extend a 27-tick data interval to 28 | The interval was out of range. |
| Extend sync from 56 ticks to 57 | The fixed-tick decoder rejected the sync length. |
| Extend status from 12 ticks to 13 | Status changed from 0 to 1. The CRC still passed because it covers only data. |

The [21 two-frame trials](verification/e951ff3/sent.csv) include 17 clean pairs and these four changes. I checked the second frame, the timestamp wrap and the disconnected line in each trial.

## What a physical setup still needs

The host knows which edge starts sync and must keep up with a two-clock read strobe. The faster receiver gives the host 1.28 µs for the two reads. I have not measured that service time on a board. A host needs a watchdog in retry mode and must discard incomplete frames. I assume a stable tick within each frame and five-tick low pulses. Missing edges or gaps outside the assumed ranges can alias after wrap. The decoder does not discover arbitrary frame boundaries or correct corrupted data.

These tests cover the digital fast-channel example. The host provides CRC handling and decoding. Physical operation also needs input inversion, a suitable line driver and pull-up, voltage compatibility, and isolation of the shared program and sensor input while loading. Electrical compliance, jitter, noise, slow-channel messages and optional pauses remain untested.
