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
2. Connect the peer's reply to `uio_in[0]` during execution. Pulse `0x20` (halt on timeout) or `0x30` (retry on timeout) for one clock, then drive command zero. The output line is `uo_out[0]`.
3. To change the UART bit period, edit the counts in uart.asm and reassemble. Bit rate is the supplied clock rate divided by clocks per bit. To change the reply window, edit the WAIT_HIGH count in retry.asm. A permanently silent peer will keep a retry program running until reset or deselection. The supplied tests intentionally expect the original timings.
4. Read the status bits and timestamp as described in the hardware reference. Reload program memory after power loss or reselection. [Reset, pins and readback](../docs/info.md)
