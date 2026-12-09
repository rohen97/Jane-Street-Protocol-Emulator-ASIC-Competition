## How it works

Each of 16 writable bytes encodes a pin action in bits 7:6 and a duration in bits 5:0. Opcodes 0 and 1 drive TX low or high for duration plus one clocks. Opcode 2 waits up to duration plus one samples for synchronized trigger high. Match continues execution and timeout halts. Both capture the 8-bit run cycle, modulo 256. Opcode 3 halts and restores idle high. Timeout retains the previous TX level.

## How to test

Assert rst_n low to clear the control registers and return TX to idle high. Hold it low for at least one rising edge, then release it while the clock is low with margin before the next rising edge. The program store retains its contents across reset. While halted, set ui to 0x10 plus the instruction address and drive the instruction on uio for one rising edge. Load all reachable addresses. Set ui to 0x20 for one clock to start, then zero. Supply the trigger on uio bit 0. Read TX, running, timeout and match on output bits 0 through 3. Set ui to 0x80 to read the captured timestamp.

## External hardware

A digital host supplies the clock, command and program bytes.
