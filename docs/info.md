## How it works

I built two programmable four-pin engines for testing digital devices. They can run independently or signal each other. I can emulate a sensor, change a reply after reading a command and mark the faulty transfer on another pin. I kept my original byte sequencer as the reset mode.

### V5 recovery

I kept the V3 programming interface. During an AUTO frame I also capture brief rises on the select wire. A captured rise can cancel a partial reply or satisfy the final release wait. The output can reopen after four selected clock edges. Ordinary pin waits still use the original sampled input. The minimum reliable pulse width needs measurement on hardware.

### V3 option

AUTO lets me recover from deselection without reloading the program. WINDOW selects circular recording, and TRIP anchors the pre- and post-event history. I read C7 after stopping to reconstruct slot order. Ordinary programs retain the original append-only behaviour. The fine-delay experiment uses separate external components.

### Dual mode

From idle byte mode, send 0x4E on UI for one rising edge. Pin group A uses UIO bits 0 through 3 and group B uses bits 4 through 7. The host loads instructions on UI alone. Each bank holds 32 words of 24 bits. Both engines start together. They see inputs through two registers and share a 16-bit clock counter. Each can retain 16 events. I read these after the transaction, so the host can stay quiet while the pins are active.

I can drive levels for a programmed time, wait for a masked input pattern, shift bits, compare a received byte, loop, retry with an attempt limit or wait for the other engine. A matching final sample wins. A timeout can restart the program or terminate the lane and release all pins. A retry leaves the pins alone until the entry program changes them.

### Original byte mode

I designed this sequencer to reproduce timed exchanges and diagnose a missed reply. The host loads a program while stopped. A four-bit program counter selects one byte at a time and wraps from address 15 to 0. Each drive or wait can start on the clock immediately following the previous instruction. I pass the input through two registers before testing its level.

Each of 16 writable bytes encodes a pin action in bits 7:6 and a duration in bits 5:0. Opcodes 0 and 1 drive TX low or high for 1 to 64 clocks (encoded count plus one). Opcode 2 waits up to duration plus one samples for synchronized trigger high. Match continues execution. On timeout the start command determines whether to halt or restart. Both capture the 8-bit run cycle, modulo 256. Opcode 3 halts and restores idle high. Halt-on-timeout retains the previous TX level. Retry-on-timeout sets TX high.

A reply on the last wait sample wins. The first execution clock after start has timestamp zero. Every completed wait replaces the previous timestamp. A drive or HALT leaves the latest verdict unchanged. Reading both halves before the next capture is the host's responsibility.

## How to test

### V5 interruption test

I interrupt an SPI reply, ask again and check that the sensor stays silent during the entire next command. I also check the partial and complete replies. I repeat the interruption on either lane and both together. The independent pin tests are test/v5_edges.py and test/v5_pulse.py.

### V3 option

AUTO lets me recover from deselection without reloading the program. WINDOW selects circular recording, and TRIP anchors the pre- and post-event history. I read C7 after stopping to reconstruct slot order. Ordinary programs retain the original append-only behaviour. The fine-delay experiment uses separate external components.

### Dual mode

Hold reset low for at least one rising edge with enable high, then deassert it while the clock is low. For a one-clock pulse on UIO0, apply these hexadecimal UI bytes, one per rising edge. Leave UIO0 free of other drivers.

    4E 40 51 51 51 50 50 50 50 50 50 50 50 50 41 4A 00 00

The first six data nibbles form 0x111000, which drives pin 0 high for one clock. The next six form STOP. Commands 0x40 and 0x41 clear and select each program bank. B stays empty. Command 0x4A starts both engines, and the two zeroes clock the pulse and the stop. Check UIO0 output enable to distinguish the pulse from a floating line. UO returns 0xA0 when both engines have stopped.

Before a start, 0xC6 reports partial words or loader errors in bits 0 and 1. Clear and reload any affected bank. Command 0x4B aborts while retaining logs. Select a record with 0x80 through 0x8F on A, or 0xA0 through 0xAF on B. Read UO with UI set to 0xC0 through 0xC4 for low and high receive bytes, tag, then low and high timestamp bytes. Command 0xC5 returns count in bits 4 through 0, terminal timeout in bit 6 and overflow in bit 7. A new start clears both logs. Command 0x4F returns to byte mode. See docs/isa-v2.md in the repository for all fields.

### Original byte mode

Assert rst_n low to clear the control registers and return TX to idle high. Hold it low for at least one rising edge, then release it while the clock is low with margin before the next rising edge. The program store retains its contents across reset. While halted, set ui to 0x10 plus the instruction address and drive the instruction on uio for one rising edge. Load all reachable addresses. Set ui to 0x20 for one clock to start, then zero. Supply the trigger on uio bit 0.

In byte mode output bits 0 through 3 carry TX/chip select, running, timeout and match, respectively. To read the captured byte, select `ui=0x80` and save `uo[7:4]` as the low nibble. Select `ui=0x81` and save `uo[7:4]` as the high nibble. Combine them as `(high << 4) | low`, then return `ui` to zero. Neither read needs a clock edge. Read after halt or before the next capture, start or reset so that both halves come from the same timestamp. Hosts written for revision `6e6e6f8` must replace their single full-byte read with these two reads.

## External hardware

A digital host supplies the clock, command and program bytes. In dual mode I leave the bidirectional pins connected to the test device. I use external pull-ups on open-drain lines and configure open drain before driving. I never connect two active push-pull drivers together. The paired examples model external links between the groups. There are no such links inside the chip.

### Original byte mode

The program bus shares bit zero with the reply pin. While loading, isolate any external driver that could contend with the host. Before starting, switch to the peer with command zero for two idle clocks. Otherwise a program beginning with WAIT_HIGH could see the low bit of the last write. WAIT_HIGH samples a level, so a signal already high at the start of a wait can also trigger it.

### Timeout recovery in byte mode

Start command 0x20 keeps the original halt policy. Start command 0x30 releases TX high on a missed deadline and restarts at address zero. Program a high guard interval at entry to space attempts. Persistent silence repeats until reset or deselection. The timestamp is the latest verdict in clocks since start, modulo 256.

At 25 MHz the same simulated encoder ignored three selects and replied 20 ns after select four. Starting once, the four-byte engine program (4e 00 84 c0) recovered in RTL and routed gate simulation. The engine recorded the match 2640 ns after the first select, 120 ns after select four. The RP2040 PIO retry program also recovered, reporting three timeouts and a match on sample three. In halt mode both engines stopped after the first timeout. This demonstrates host-independent recovery on both architectures. PIO queued individual reports while the ASIC exposed the latest verdict. These are simulation results.

### Other byte programs

I also tested a four-byte diagnostic with HIGH 13, LOW 1, WAIT_HIGH 6 and HALT. Start it with 0x30 at 25 MHz. A host that observes a successful halt within 1281 execution clocks can recover the attempt number and sample. I require a quiet input before selection. An expired window must be discarded because timestamps repeat.

For SENT reception I use an external input inverter and treat TX low as a two-clock read strobe. In the calibrated demonstration the host supplies a 640 ns clock and starts in retry mode. The host supplies frame alignment, reads both halves on each strobe, decodes the intervals and checks the CRC. Physical operation would require a suitable external interface and timely host reads. The repository includes the program generator, pin simulations and host decoder.
