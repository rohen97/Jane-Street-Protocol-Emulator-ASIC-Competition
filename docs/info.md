## How it works

Each of 16 writable bytes encodes a pin action in bits 7:6 and a duration in bits 5:0. Opcodes 0 and 1 drive TX low or high for duration plus one clocks. Opcode 2 waits up to duration plus one samples for synchronized trigger high. Match continues execution and timeout halts. Both capture the 8-bit run cycle, modulo 256. Opcode 3 halts and restores idle high. Timeout retains the previous TX level.

## How to test

Assert rst_n low to clear the control registers and return TX to idle high. Hold it low for at least one rising edge, then release it while the clock is low with margin before the next rising edge. The program store retains its contents across reset. While halted, set ui to 0x10 plus the instruction address and drive the instruction on uio for one rising edge. Load all reachable addresses. Set ui to 0x20 for one clock to start, then zero. Supply the trigger on uio bit 0.

Output bits 0 through 3 always carry TX/chip select, running, timeout and match, respectively. To read the captured byte, select `ui=0x80` and save `uo[7:4]` as the low nibble. Select `ui=0x81` and save `uo[7:4]` as the high nibble. Combine them as `(high << 4) | low`, then return `ui` to zero. Neither read needs a clock edge. Read after halt or before the next capture, start or reset so that both halves come from the same timestamp. Hosts written for revision `6e6e6f8` must replace their single full-byte read with these two reads.

## External hardware

A digital host supplies the clock, command and program bytes.
