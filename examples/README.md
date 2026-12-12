# Assemble and run the examples

From the repository root, run the following with Python 3, Icarus Verilog and a POSIX shell (Linux or WSL). The script assembles each source, clocks the bytes into the RTL through the host pins and checks the resulting waveform or verdict.

```sh
sh examples/run.sh
```

The UART test checks every clock of an 8N1 frame carrying 0xA6. The encoder model waits for the fourth select before driving its reply. Look for `PASS two UART frames`, `REQUESTS 4` and `OBS 1 81 2640 200`. The four observation fields are the match bit, captured run clock, match time in ns from first select, and first release time in ns from first select. The first release belongs to a timed-out request.

## Make a loadable image

```sh
python3 tools/assemble.py examples/uart.asm uart.hex
python3 tools/assemble.py examples/retry.asm retry.hex
```

The output is one hexadecimal byte per line, starting at address zero. The retry image is `4e 00 84 c0`. Mnemonics ignore case. Counts are decimal. A hash starts a comment. There are 16 instruction addresses. Program execution wraps from 15 to zero. Load every reachable address, and terminate a finite program with HALT.

| Assembly | Byte | Action on a rising clock edge |
|---|---|---|
| LOW n | 0x00 + n − 1 | Drive TX low for n clocks |
| HIGH n | 0x40 + n − 1 | Drive TX high for n clocks |
| WAIT_HIGH n | 0x80 + n − 1 | Inspect up to n synchronized input samples and capture the run clock on match or timeout |
| HALT | 0xC0 | Set TX high and stop |

Counts run from 1 to 64. A match advances to the next instruction, including on the final sample. Select the timeout policy when starting the program. The assembler emits the same bytes for either policy.

## Load another waveform or deadline

1. With the project selected and reset released, wait for running to be zero. For byte i, hold the byte on `uio_in` and command `0x10 + i` on `ui_in` through one rising edge.
2. Hand `uio_in[0]` over to the peer and allow two idle clocks with command zero before starting. This flushes the loader bit from the input synchronizer. Pulse `0x20` (halt on timeout) or `0x30` (retry on timeout) for one clock, then drive command zero. The output line is `uo_out[0]`.
3. To change the UART bit period, edit the counts in uart.asm and reassemble. Bit rate is the supplied clock rate divided by clocks per bit. To change the reply window, edit the WAIT_HIGH count in retry.asm. A permanently silent peer will keep a retry program running until reset or deselection. The supplied tests intentionally expect the original timings.
4. Read the status bits and timestamp as described in the hardware reference. Reload program memory after power loss or reselection. [Reset, pins and readback](../docs/info.md)

## Decode a retry

Use exactly `4d 00 84 c0` at 25 MHz and start with `0x30`. Hold the input low while deselected. A reply must rise after selection and stay high until release. The two input registers make the first possible positive decision sample three. A peer that is already high, a changed wait count or a different guard invalidates this decoder.

```sh
python3 tools/assemble.py examples/diagnostic.asm diagnostic.hex
python3 tools/decode_retry.py 77 0x9 1281
# attempt=4 timeouts=3 sample=3
```

The arguments are the captured timestamp, low status nibble and measured execution clocks at the status check. Count the first rising edge **after** start as one. Arrange for the host to latch status at edge 1281 or observe a successful halt earlier. If the engine is still running at the deadline, record an expired window and reset it. Once halted, read the two timestamp halves. The hardware keeps retrying if left alone. A late match could have the same timestamp as an early one, so never substitute 1281 for an unknown elapsed time.

The original 840 ns benchmark uses `HIGH 15`. The diagnostic uses `HIGH 14`, a 600 ns deselected interval between attempts and an 800 ns request period. This changes the timestamp arithmetic. [Derivation](../README.md#recovering-the-missing-attempts)

## Generate UART and LIN programs

The generator prints assembly. It merges adjacent identical bits and lets HALT supply the final high interval. Keep the line idle through any final high data bits and the stop bit, even if running drops early. UART 8N1 takes ten bit times. The following commands use four clocks per bit.

```sh
python3 tools/frames.py uart 0xA6 > uart.asm
python3 tools/frames.py lin 0 > header.asm
python3 tools/assemble.py header.asm header.hex
python3 tools/frames.py lin-sync 2 > sync.asm
python3 tools/frames.py lin-pid 2 > pid.asm
python3 tools/assemble.py sync.asm sync.hex
python3 tools/assemble.py pid.asm pid.hex
python3 -B test/program_matrix.py
```

For a 10 kbit/s LIN header supply a 40 kHz clock. ID 0 fits in one image, while ID 2 needs two. Start the sync image with `0x20`, allow 96 clocks for break, delimiter and sync, then write the protected identifier image at one byte per clock. Supply two idle clocks, pulse start for one clock and allow 40 clocks for the identifier. The test checks that the output stays high during loading and the header ends within 4.76 ms. A physical bus also needs a LIN transceiver. The examples cover the digital header only. [LIN specification, §§2.3.1–2.3.2](https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/16-bit/18786/3/LIN_Specification_Package_2.2A.pdf#page=31)
