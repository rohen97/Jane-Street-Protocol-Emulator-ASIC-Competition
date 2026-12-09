# What should a chip do when the other device stays silent?

A magnetic encoder ordinarily answers when selected. Suppose the first three requests go unanswered and the fourth receives a reply. Can the controller recover on its own? Can someone reading the result tell which clock saw the reply? We built a small programmable chip around those questions. In simulation of the routed design, four program bytes were enough to issue the requests, recognize the fourth reply and release the device. The host pressed start once. [Pin trace](verification/cb3bf22/replay.txt)

## From wires to a program

A protocol is an agreement about what levels on a wire mean and when to look at them. For a UART transmitter, holding the wire low for one bit time announces the start of a byte. The receiver then expects eight data bits at regular intervals and a high stop bit. Change the levels and you send a different byte. Change the durations and you change the rate.

An encoder adds a question a list of output levels cannot answer. After pulling its select wire low, the controller must watch another wire for a reply. Waiting forever would leave the device selected. Giving up one sample early would reject a valid device. We split the problem into three operations a program can express: **drive a level for a duration, observe an input up to a deadline, and finish the exchange**. This gives us two quite different demonstrations on one layout: UART transmission and the selection handshake of an AS5040 encoder. Reading its angle would require a subsequent clocked data transfer. [UART program](../examples/uart.asm) · [Encoder exchange and datasheet](../bench/as5040/README.md#the-peripheral-exchange)

## What succeeded

We loaded two programs into the same routed design. In the first, the chip transmitted a UART frame and the test checked the level of every bit. In the second, a simulated encoder ignored three requests and answered the fourth. With a single start command, the chip issued all four requests, captured the reply and released the encoder. The host could then read the result without disturbing the select wire. That is the flexibility we set out to demonstrate: changing the bytes in memory changed both the waveform and how the chip responded to an external device. [Runnable examples](../examples/README.md) · [Routed pin trace](verification/cb3bf22/replay.txt)

The 8×4 layout also met its 50 MHz setup and hold constraints and passed all ten Tiny Tapeout prechecks. These are pre-fabrication results. One clock-buffer fanout violation remains documented. [Physical verification](physical-results.md#routed-programmable-timeout-recovery)

## What makes this design distinctive

Consider the last sample before a deadline. If the input is high on that sample, the exchange succeeds. If it is still low, the exchange times out. Our **one-byte wait instruction** makes that decision and records the clock on the same edge. The host chooses the consequence once, when it starts the program: stop on the first timeout so it can be inspected, or release the device and retry from the beginning. The same program bytes support both policies. [Instruction set and start commands](info.md)

The payoff is measurable. At 25 MHz our retry program occupied **4 bytes versus 22 bytes** for our RP2040 PIO implementation, an 18-byte saving on this exchange. Both recovered without host intervention and released the encoder 140 ns after its reply. PIO also kept a history of all four attempts, while our design exposed the latest verdict and timestamp. The distinctive contribution is how little a program has to say to get a timed, observable recovery. [Side-by-side measurements and programs](../bench/as5040/README.md#routed-halt-or-retry-comparison)

## What we learned from existing designs

| Question | Source and decision |
|---|---|
| What can a programmable I/O engine already do? | Raspberry Pi PIO can express the retry loop. That made it a useful baseline. We implemented the same exchange there and compared the program images and the edges a peripheral would actually see. [RP2040 datasheet, chapter 3](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) |
| How should we test a peripheral? | Pico de Gallo's UART echo and SPI loopback examples suggested giving the peer its own behavior. In our test it counts actual falling select edges before deciding to reply. A controller that stops after one request cannot pass simply because enough time has elapsed. [Pico de Gallo examples](https://github.com/OpenDevicePartnership/pico-de-gallo/tree/3a6654a88cc5052c2537b4433741f5a1228f7f0e/crates/pyco-de-gallo/examples) |
| What happens when a device misbehaves? | The Linux I²C fault injector provides precedent for deliberately disrupting a bus and checking recovery. We chose one fault we could specify precisely: a peer that remains silent through a programmed deadline. [Linux fault injector](https://docs.kernel.org/i2c/gpio-fault-injection.html) |
| What could we reuse? | Tiny Tapeout supplied the shuttle interface and build infrastructure. We wrote the engine and its programs. The pico-ice FPGA wrapper and OpenRPDK28 were design references. The submitted cells and layout use IHP CMOS5L. [Source-by-source provenance](provenance.md) |

Two papers help interpret the evidence in this write-up. Chaney and Molnar observed that a flip-flop can take time to settle when an external signal changes near its sampling edge. Our input passes through two registers, and our deadline is defined at their synchronized output. A digital simulation can verify which sample wins while leaving the physical settling probability unmeasured. In a different domain, Musuvathi and colleagues showed how controlling thread schedules makes rare failures reproducible. The analogous choice here is to control the peer's arrival times and retain its trace. These are background references for interpreting the tests; the implementations and experiments are documented above. [Chaney and Molnar, 1973](https://doi.org/10.1109/T-C.1973.223730) · [Musuvathi et al., OSDI 2008](https://www.microsoft.com/en-us/research/publication/finding-and-reproducing-heisenbugs-in-concurrent-programs/)

## Why the engine looks this way

A host writes up to 16 instruction bytes while the engine is stopped. Once started, a four-bit program counter selects a byte each time the engine advances. Two bits choose the operation. The remaining six encode a count from one to 64. This makes a long high or low pulse as cheap to store as a short one. UART needs no special opcode: the example spends eight clocks per bit and transmits the byte 0xA6, least significant bit first. [Assembler and loading instructions](../examples/README.md)

The wait instruction couples the decision to a timestamp. A high input on the last allowed synchronized sample wins. If all samples are low, the engine records a timeout. Its eight-bit timestamp records the run clock, wraps every 256 clocks, and is overwritten by the next verdict. A start command chooses whether a timeout should preserve the pin level and stop, or release the pin high and restart at instruction zero. A debugger can freeze the first failure. An unattended probe can try again. [Instruction and pin reference](info.md) · [RTL](../src/project.v)

## Four bytes, four requests

The retry program reads almost like the experiment itself.

```text
HIGH 15       # allow time for the encoder to be deselected
LOW 1         # select it
WAIT_HIGH 5   # watch for its reply on five clock samples
HALT          # on success, release select and stop
```

At 25 MHz each clock lasts 40 ns. On a timeout, retry mode releases select and returns to the first instruction. The peer stays silent three times. It answers 20 ns after the fourth select. The table uses the first select as time zero, so it excludes initial program loading and startup.

| Observation | Routed ASIC simulation | RP2040 PIO emulation |
|---|---:|---:|
| Retry program image | 4 bytes | 22 bytes |
| Request times | 0, 840, 1680, 2520 ns | 0, 840, 1680, 2520 ns |
| Release after each silent request | 200 ns after select | 280 ns after select |
| Fourth reply arrives | 2540 ns | 2540 ns |
| Final release | 2680 ns | 2680 ns |
| What the host can read afterward | Latest verdict and timestamp | Three timeout reports and one match in the FIFO |

The ASIC recorded the match at 2640 ns, 100 ns after the input rose. Both devices released the encoder 140 ns after the reply. The advantage demonstrated here is program size for a specific exchange. The ASIC puts timing, capture and timeout policy in hardware. PIO spends instructions on those jobs and gives the host a history of the attempts. These figures describe program storage and simulated pin timing. They do not measure general throughput, energy or silicon latency. [Programs, method and results](../bench/as5040/README.md#routed-halt-or-retry-comparison)

## How the tests changed the design

**First, make the boundary unambiguous.** An independent test computes the expected result for every six-bit deadline and shifts the reply through the sampling window. It checks 1,953 matches and 191 timeouts. Another test runs past clock 255 and checks that a capture at cycle 268 reads back as 12. These cases catch off-by-one errors that an ordinary successful exchange would hide. [Deadline sweep](../test/deadline_sweep.v) · [Rollover test](../test/timestamp_wrap.v)

**Then test what was actually built.** Two early layouts passed physical checks but failed their first UART frame in gate simulation. Unknown counter bits propagated to the output. We corrected counter initialization and gave the control registers explicit reset, then reran startup and reset-during-transmission tests. Later the encoder revealed a separate bug: reading an odd timestamp could accidentally release chip select. We gave status and chip select permanent output bits and moved timestamp reads to the upper nibble. The regression now watches the pin during both reads. [Failure history and fixes](physical-results.md)

**Finally, make the peer difficult to predict.** The seeded test varies arrival phase and inserts bursts of silence. All 128 independently started trials passed on the routed model, with 55 matches and 73 timeouts. That answers a different question from the fourth-reply trial, where restarting from the host would invalidate the experiment. We kept both. [Seeded observations](verification/cb3bf22/stress.csv) · [Continuous-run test](../bench/as5040/back_to_back.py)

The verified layout fits 8×4 tiles. At a 50 MHz clock constraint, its smallest setup and hold margins across the three reported corners were +10.702 ns and +0.124 ns. All ten Tiny Tapeout prechecks passed. One clock buffer drives 16 loads against a fanout limit of eight. The gate simulation verifies digital behavior; the extracted timing reports assess timing margin. Physical board measurements remain future work. [Timing and precheck evidence](physical-results.md#routed-programmable-timeout-recovery)

## What we would improve next

1. **Remember what happened before success.** After three timeouts the ASIC keeps only the fourth verdict. A retry counter or small result queue would let a host distinguish a healthy device from an intermittent one. Test it with long silent runs and define the overflow behavior before measuring the extra area.
2. **Complete the encoder read.** A second independently controlled output for the serial clock and a shift register for sampled bits would let a program collect the angle and check parity. Repeating the comparison on an entire transfer would show how much of the four-byte advantage survives a larger workload.
3. **Measure the real boundary.** On a fabricated part, sweep an independent peer's reply across a sampling edge and record the observed distribution. Sweep supply and clock where the board permits, and revisit the clock-buffer fanout. For future fault injection, a seeded delay generator in the peer could produce correlated failures while preserving the ability to replay the same sequence. Physical randomness would be useful for exploring a distribution; the controller's keep-or-time-out decision should remain defined for every sampled trace.

## AI assistance

Codex assisted with source review, design alternatives, RTL, test programs, the assembler, debugging, flow execution and writing. The recorded results come from executable tests, routed artifacts and tool reports. The repository includes the early failures, the comparison programs and the surviving fanout issue so readers can audit the claims. [Verified layout and archive](https://github.com/rohen97/protocol-emulator-asic/releases/tag/prototype-8x4-cb3bf22)
